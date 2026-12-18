import os
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
        LoginManager,
        UserMixin,
        login_user,
        login_required,
        logout_user,
        current_user,
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-prod")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///todo.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"


class User(UserMixin, db.Model):
        __tablename__ = "user"

        id = db.Column(db.Integer, primary_key=True)
        username = db.Column(db.String(80), unique=True, nullable=False)
        password_hash = db.Column(db.String(256), nullable=False)
        lists = db.relationship(
                "TodoList",
                backref="owner",
                lazy=True,
                cascade="all, delete-orphan",
        )

        def set_password(self, password):
                self.password_hash = generate_password_hash(password)

        def check_password(self, password):
                return check_password_hash(self.password_hash, password)


class TodoList(db.Model):
        __tablename__ = "todo_list"

        id = db.Column(db.Integer, primary_key=True)
        title = db.Column(db.String(150), nullable=False)
        user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
        items = db.relationship(
                "TodoItem",
                backref="todo_list",
                lazy=True,
                cascade="all, delete-orphan",
        )

        @property
        def open_item_count(self):
                return sum(1 for item in self.items if not item.is_done)

        @property
        def done_item_count(self):
                return sum(1 for item in self.items if item.is_done)

        @property
        def total_item_count(self):
                return len(self.items)


class TodoItem(db.Model):
        __tablename__ = "todo_item"

        id = db.Column(db.Integer, primary_key=True)
        description = db.Column(db.String(255), nullable=False)
        is_done = db.Column(db.Boolean, default=False, nullable=False)
        list_id = db.Column(db.Integer, db.ForeignKey("todo_list.id"), nullable=False)


@login_manager.user_loader
def load_user(user_id):
        return db.session.get(User, int(user_id))


def get_owned_list_or_404(list_id):
        return TodoList.query.filter_by(id=list_id, user_id=current_user.id).first_or_404()


def get_owned_item_or_404(item_id):
        return (
                TodoItem.query.join(TodoList)
                .filter(TodoItem.id == item_id, TodoList.user_id == current_user.id)
                .first_or_404()
        )


@app.route("/")
def index():
        if current_user.is_authenticated:
                return redirect(url_for("dashboard"))
        return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
        if current_user.is_authenticated:
                return redirect(url_for("dashboard"))
        if request.method == "POST":
                username = request.form.get("username", "").strip()
                password = request.form.get("password", "")
                if not username or not password:
                        flash("Username and password are required.", "error")
                        return render_template("register.html")
                if User.query.filter_by(username=username).first():
                        flash("That username is already taken.", "error")
                        return render_template("register.html")
                user = User(username=username)
                user.set_password(password)
                db.session.add(user)
                db.session.commit()
                flash("Account created. Please log in.", "success")
                return redirect(url_for("login"))
        return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
        if current_user.is_authenticated:
                return redirect(url_for("dashboard"))
        if request.method == "POST":
                username = request.form.get("username", "").strip()
                password = request.form.get("password", "")
                if not username or not password:
                        flash("Username and password are required.", "error")
                        return render_template("login.html")
                user = User.query.filter_by(username=username).first()
                if user and user.check_password(password):
                        login_user(user)
                        return redirect(url_for("dashboard"))
                flash("Invalid username or password.", "error")
        return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
        logout_user()
        return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
        lists = TodoList.query.filter_by(user_id=current_user.id).order_by(TodoList.id.desc()).all()
        return render_template("dashboard.html", lists=lists)


@app.route("/lists/create", methods=["POST"])
@login_required
def create_list():
        title = request.form.get("title", "").strip()
        if not title:
                flash("List title cannot be empty.", "error")
                return redirect(url_for("dashboard"))
        new_list = TodoList(title=title, user_id=current_user.id)
        db.session.add(new_list)
        db.session.commit()
        flash("List created.", "success")
        return redirect(url_for("dashboard"))


@app.route("/lists/<int:list_id>/rename", methods=["POST"])
@login_required
def rename_list(list_id):
        todo_list = get_owned_list_or_404(list_id)
        title = request.form.get("title", "").strip()
        if not title:
                flash("List title cannot be empty.", "error")
                return redirect(url_for("dashboard"))
        todo_list.title = title
        db.session.commit()
        flash("List renamed.", "success")
        return redirect(url_for("dashboard"))


@app.route("/lists/<int:list_id>/delete", methods=["POST"])
@login_required
def delete_list(list_id):
        todo_list = get_owned_list_or_404(list_id)
        db.session.delete(todo_list)
        db.session.commit()
        flash("List deleted.", "success")
        return redirect(url_for("dashboard"))


@app.route("/lists/<int:list_id>/items/create", methods=["POST"])
@login_required
def create_item(list_id):
        todo_list = get_owned_list_or_404(list_id)
        description = request.form.get("description", "").strip()
        if not description:
                flash("Item description cannot be empty.", "error")
                return redirect(url_for("dashboard"))
        if len(description) > 255:
                flash("Item description must be 255 characters or fewer.", "error")
                return redirect(url_for("dashboard"))
        item = TodoItem(description=description, todo_list=todo_list)
        db.session.add(item)
        db.session.commit()
        flash("Item added.", "success")
        return redirect(url_for("dashboard"))


@app.route("/items/<int:item_id>/toggle", methods=["POST"])
@login_required
def toggle_item(item_id):
        item = get_owned_item_or_404(item_id)
        item.is_done = not item.is_done
        db.session.commit()
        flash("Item marked as done." if item.is_done else "Item marked as open.", "success")
        return redirect(url_for("dashboard"))


@app.route("/items/<int:item_id>/edit", methods=["POST"])
@login_required
def edit_item(item_id):
        item = get_owned_item_or_404(item_id)
        description = request.form.get("description", "").strip()
        if not description:
                flash("Item description cannot be empty.", "error")
                return redirect(url_for("dashboard"))
        if len(description) > 255:
                flash("Item description must be 255 characters or fewer.", "error")
                return redirect(url_for("dashboard"))
        item.description = description
        db.session.commit()
        flash("Item updated.", "success")
        return redirect(url_for("dashboard"))


@app.route("/items/<int:item_id>/delete", methods=["POST"])
@login_required
def delete_item(item_id):
        item = get_owned_item_or_404(item_id)
        db.session.delete(item)
        db.session.commit()
        flash("Item deleted.", "success")
        return redirect(url_for("dashboard"))


with app.app_context():
        db.create_all()

if __name__ == "__main__":
        app.run(debug=True)