import os
import sys
import unittest

# Configure an in-memory database before importing app so no .db file is created.
os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["SECRET_KEY"] = "test-secret-key"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app, db, User, TodoList, TodoItem  # noqa: E402


class TodoItemRoutesTestCase(unittest.TestCase):
        def setUp(self):
                app.config["TESTING"] = True
                self.client = app.test_client()
                self.ctx = app.app_context()
                self.ctx.push()
                db.drop_all()
                db.create_all()

                self.alice = User(username="alice")
                self.alice.set_password("alice-pass")
                self.bob = User(username="bob")
                self.bob.set_password("bob-pass")
                db.session.add_all([self.alice, self.bob])
                db.session.commit()

                self.alice_list = TodoList(title="Alice List", user_id=self.alice.id)
                self.bob_list = TodoList(title="Bob List", user_id=self.bob.id)
                db.session.add_all([self.alice_list, self.bob_list])
                db.session.commit()

                self.alice_list_id = self.alice_list.id
                self.bob_list_id = self.bob_list.id

        def tearDown(self):
                db.session.remove()
                db.drop_all()
                self.ctx.pop()

        def login(self, username, password):
                return self.client.post(
                        "/login",
                        data={"username": username, "password": password},
                        follow_redirects=False,
                )

        def get_flashes(self):
                with self.client.session_transaction() as sess:
                        return list(sess.get("_flashes", []))

        def test_unauthenticated_item_routes_redirect_to_login(self):
                item = TodoItem(description="Private task", list_id=self.alice_list_id)
                db.session.add(item)
                db.session.commit()

                routes = [
                        (f"/lists/{self.alice_list_id}/items/create", {"description": "New"}),
                        (f"/items/{item.id}/toggle", {}),
                        (f"/items/{item.id}/edit", {"description": "Hacked"}),
                        (f"/items/{item.id}/delete", {}),
                ]
                for path, data in routes:
                        resp = self.client.post(path, data=data, follow_redirects=False)
                        self.assertEqual(resp.status_code, 302)
                        self.assertIn("/login", resp.headers["Location"])

                refreshed = db.session.get(TodoItem, item.id)
                self.assertIsNotNone(refreshed)
                self.assertEqual(refreshed.description, "Private task")
                self.assertFalse(refreshed.is_done)

        def test_create_item_happy_path_and_counts(self):
                self.login("alice", "alice-pass")
                resp = self.client.post(
                        f"/lists/{self.alice_list_id}/items/create",
                        data={"description": "  Buy milk  "},
                        follow_redirects=False,
                )
                self.assertEqual(resp.status_code, 302)
                self.assertTrue(resp.headers["Location"].endswith("/dashboard"))
                self.assertIn(("success", "Item added."), self.get_flashes())

                todo_list = db.session.get(TodoList, self.alice_list_id)
                self.assertEqual(todo_list.total_item_count, 1)
                self.assertEqual(todo_list.open_item_count, 1)
                self.assertEqual(todo_list.done_item_count, 0)
                self.assertEqual(todo_list.items[0].description, "Buy milk")
                self.assertFalse(todo_list.items[0].is_done)

        def test_create_item_validation_errors(self):
                self.login("alice", "alice-pass")

                # Empty / whitespace-only
                resp = self.client.post(
                        f"/lists/{self.alice_list_id}/items/create",
                        data={"description": "   "},
                        follow_redirects=False,
                )
                self.assertEqual(resp.status_code, 302)
                self.assertIn(("error", "Item description cannot be empty."), self.get_flashes())

                # Exceeds max length (255)
                resp = self.client.post(
                        f"/lists/{self.alice_list_id}/items/create",
                        data={"description": "a" * 256},
                        follow_redirects=False,
                )
                self.assertEqual(resp.status_code, 302)
                self.assertIn(
                        ("error", "Item description must be 255 characters or fewer."),
                        self.get_flashes(),
                )
                self.assertEqual(TodoItem.query.count(), 0)

                # Boundary: exactly 255 characters succeeds
                resp = self.client.post(
                        f"/lists/{self.alice_list_id}/items/create",
                        data={"description": "a" * 255},
                        follow_redirects=False,
                )
                self.assertEqual(resp.status_code, 302)
                self.assertEqual(TodoItem.query.count(), 1)

        def test_create_item_rejects_other_users_or_missing_list(self):
                self.login("alice", "alice-pass")

                resp_other = self.client.post(
                        f"/lists/{self.bob_list_id}/items/create",
                        data={"description": "Sneaky item"},
                )
                self.assertEqual(resp_other.status_code, 404)

                resp_missing = self.client.post(
                        "/lists/99999/items/create",
                        data={"description": "Ghost item"},
                )
                self.assertEqual(resp_missing.status_code, 404)
                self.assertEqual(TodoItem.query.count(), 0)

        def test_toggle_item_updates_status_flashes_and_counts(self):
                item1 = TodoItem(description="Task 1", list_id=self.alice_list_id)
                item2 = TodoItem(description="Task 2", list_id=self.alice_list_id)
                db.session.add_all([item1, item2])
                db.session.commit()

                self.login("alice", "alice-pass")

                # Mark done
                resp = self.client.post(f"/items/{item1.id}/toggle", follow_redirects=False)
                self.assertEqual(resp.status_code, 302)
                self.assertIn(("success", "Item marked as done."), self.get_flashes())

                todo_list = db.session.get(TodoList, self.alice_list_id)
                self.assertTrue(db.session.get(TodoItem, item1.id).is_done)
                self.assertEqual(todo_list.total_item_count, 2)
                self.assertEqual(todo_list.open_item_count, 1)
                self.assertEqual(todo_list.done_item_count, 1)

                # Mark open again
                resp = self.client.post(f"/items/{item1.id}/toggle", follow_redirects=False)
                self.assertEqual(resp.status_code, 302)
                self.assertIn(("success", "Item marked as open."), self.get_flashes())

                todo_list = db.session.get(TodoList, self.alice_list_id)
                self.assertFalse(db.session.get(TodoItem, item1.id).is_done)
                self.assertEqual(todo_list.open_item_count, 2)
                self.assertEqual(todo_list.done_item_count, 0)

        def test_edit_item_happy_path_and_validation(self):
                item = TodoItem(description="Original", is_done=True, list_id=self.alice_list_id)
                db.session.add(item)
                db.session.commit()

                self.login("alice", "alice-pass")

                # Reject empty
                resp = self.client.post(
                        f"/items/{item.id}/edit",
                        data={"description": "   "},
                        follow_redirects=False,
                )
                self.assertEqual(resp.status_code, 302)
                self.assertIn(("error", "Item description cannot be empty."), self.get_flashes())
                self.assertEqual(db.session.get(TodoItem, item.id).description, "Original")

                # Reject >255 chars
                resp = self.client.post(
                        f"/items/{item.id}/edit",
                        data={"description": "x" * 256},
                        follow_redirects=False,
                )
                self.assertEqual(resp.status_code, 302)
                self.assertIn(
                        ("error", "Item description must be 255 characters or fewer."),
                        self.get_flashes(),
                )
                self.assertEqual(db.session.get(TodoItem, item.id).description, "Original")

                # Valid edit preserves is_done
                resp = self.client.post(
                        f"/items/{item.id}/edit",
                        data={"description": "  Updated task  "},
                        follow_redirects=False,
                )
                self.assertEqual(resp.status_code, 302)
                self.assertIn(("success", "Item updated."), self.get_flashes())
                refreshed = db.session.get(TodoItem, item.id)
                self.assertEqual(refreshed.description, "Updated task")
                self.assertTrue(refreshed.is_done)

        def test_delete_item_happy_path_and_counts(self):
                item1 = TodoItem(description="Keep me", list_id=self.alice_list_id)
                item2 = TodoItem(description="Delete me", list_id=self.alice_list_id)
                db.session.add_all([item1, item2])
                db.session.commit()

                self.login("alice", "alice-pass")
                resp = self.client.post(f"/items/{item2.id}/delete", follow_redirects=False)
                self.assertEqual(resp.status_code, 302)
                self.assertIn(("success", "Item deleted."), self.get_flashes())

                self.assertIsNone(db.session.get(TodoItem, item2.id))
                todo_list = db.session.get(TodoList, self.alice_list_id)
                self.assertEqual(todo_list.total_item_count, 1)
                self.assertEqual(todo_list.open_item_count, 1)

        def test_cross_user_item_access_blocked(self):
                bob_item = TodoItem(description="Bob secret", list_id=self.bob_list_id)
                db.session.add(bob_item)
                db.session.commit()

                self.login("alice", "alice-pass")

                self.assertEqual(self.client.post(f"/items/{bob_item.id}/toggle").status_code, 404)
                self.assertEqual(
                        self.client.post(
                                f"/items/{bob_item.id}/edit",
                                data={"description": "Tampered"},
                        ).status_code,
                        404,
                )
                self.assertEqual(self.client.post(f"/items/{bob_item.id}/delete").status_code, 404)

                # Non-existent item IDs also return 404
                self.assertEqual(self.client.post("/items/99999/toggle").status_code, 404)
                self.assertEqual(
                        self.client.post("/items/99999/edit", data={"description": "X"}).status_code,
                        404,
                )
                self.assertEqual(self.client.post("/items/99999/delete").status_code, 404)

                refreshed = db.session.get(TodoItem, bob_item.id)
                self.assertIsNotNone(refreshed)
                self.assertEqual(refreshed.description, "Bob secret")
                self.assertFalse(refreshed.is_done)

        def test_cascade_delete_removes_list_items_cleanly(self):
                a1 = TodoItem(description="Alice 1", list_id=self.alice_list_id)
                a2 = TodoItem(description="Alice 2", is_done=True, list_id=self.alice_list_id)
                b1 = TodoItem(description="Bob 1", list_id=self.bob_list_id)
                db.session.add_all([a1, a2, b1])
                db.session.commit()

                self.login("alice", "alice-pass")
                resp = self.client.post(
                        f"/lists/{self.alice_list_id}/delete",
                        follow_redirects=False,
                )
                self.assertEqual(resp.status_code, 302)

                # Alice's list and both of its items are gone; Bob's item remains intact.
                self.assertIsNone(db.session.get(TodoList, self.alice_list_id))
                self.assertEqual(
                        TodoItem.query.filter_by(list_id=self.alice_list_id).count(),
                        0,
                )
                self.assertEqual(TodoItem.query.count(), 1)
                self.assertEqual(TodoItem.query.first().id, b1.id)


if __name__ == "__main__":
        unittest.main()
