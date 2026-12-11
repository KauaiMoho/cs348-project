from flask import Flask, request, session, jsonify
import sqlalchemy
from sqlalchemy.pool import NullPool
import sqlalchemy.orm
import hashlib
from dotenv import load_dotenv
import time
import os
load_dotenv()

db_url = os.getenv("DATABASE_URL")
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql+psycopg://", 1)
elif db_url.startswith("postgresql://"):
    db_url = db_url.replace("postgresql://", "postgresql+psycopg://", 1)

engine = sqlalchemy.create_engine(db_url, poolclass=NullPool, isolation_level="SERIALIZABLE", echo=False)
app = Flask(__name__)
app.secret_key = os.getenv("APP_SECRET")
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.getenv("VERCEL")),  # secure on Vercel, not on localhost
)

class Base(sqlalchemy.orm.DeclarativeBase):
    pass

class User(Base):
    __tablename__ = "users"
    user_id: sqlalchemy.orm.Mapped[int] = sqlalchemy.orm.mapped_column(primary_key=True)
    username: sqlalchemy.orm.Mapped[str] = sqlalchemy.orm.mapped_column(sqlalchemy.String(50), unique=True, index=True)
    password_hash: sqlalchemy.orm.Mapped[str] = sqlalchemy.orm.mapped_column(sqlalchemy.String(250))

class Project(Base):
    __tablename__ = "projects"
    project_id: sqlalchemy.orm.Mapped[int] = sqlalchemy.orm.mapped_column(primary_key=True)
    project_name: sqlalchemy.orm.Mapped[str] = sqlalchemy.orm.mapped_column(sqlalchemy.String(50))

class ProjectAssignment(Base):
    __tablename__ = "project_assignments"
    user_id: sqlalchemy.orm.Mapped[int] = sqlalchemy.orm.mapped_column(sqlalchemy.ForeignKey("users.user_id"), primary_key=True)
    project_id: sqlalchemy.orm.Mapped[int] = sqlalchemy.orm.mapped_column(sqlalchemy.ForeignKey("projects.project_id"), primary_key=True)

class ComputeNode(Base):
    __tablename__ = "compute_nodes"
    node_id: sqlalchemy.orm.Mapped[int] = sqlalchemy.orm.mapped_column(primary_key=True)
    cores: sqlalchemy.orm.Mapped[int] = sqlalchemy.orm.mapped_column()
    node_type: sqlalchemy.orm.Mapped[str] = sqlalchemy.orm.mapped_column(sqlalchemy.ForeignKey("node_types.name"), index=True)

class NodeType(Base):
    __tablename__ = "node_types"
    name: sqlalchemy.orm.Mapped[str] = sqlalchemy.orm.mapped_column(sqlalchemy.String(50), primary_key=True)

class AllowedNodeTypes(Base):
    __tablename__ = "allowed_node_types"
    project_id: sqlalchemy.orm.Mapped[int] = sqlalchemy.orm.mapped_column(sqlalchemy.ForeignKey("projects.project_id"), primary_key=True)
    node_type: sqlalchemy.orm.Mapped[str] = sqlalchemy.orm.mapped_column(sqlalchemy.ForeignKey("node_types.name"), primary_key=True)
    max_cores: sqlalchemy.orm.Mapped[int] = sqlalchemy.orm.mapped_column() #max cores project able to schedule.

class Allocation(Base):
    __tablename__ = "allocations"
    allocation_id: sqlalchemy.orm.Mapped[int] = sqlalchemy.orm.mapped_column(primary_key=True)
    project_id: sqlalchemy.orm.Mapped[int] = sqlalchemy.orm.mapped_column(sqlalchemy.ForeignKey("projects.project_id"))
    node_id: sqlalchemy.orm.Mapped[int] = sqlalchemy.orm.mapped_column(sqlalchemy.ForeignKey("compute_nodes.node_id"))
    start_time: sqlalchemy.orm.Mapped[int] = sqlalchemy.orm.mapped_column()
    cores: sqlalchemy.orm.Mapped[int] = sqlalchemy.orm.mapped_column()
    end_time: sqlalchemy.orm.Mapped[int] = sqlalchemy.orm.mapped_column()

Base.metadata.create_all(engine)

@app.errorhandler(KeyError)
def handle_key_error(e):
    return jsonify({"error": f"Missing field: {e.args[0]}"}), 400

@app.post('/api/account/signup')
def signup_account():

    data = request.get_json()

    with sqlalchemy.orm.Session(engine) as db:
        user = db.scalar(
            sqlalchemy.select(User)
            .where(User.username == data["username"])
        )
        if user is not None:
            return jsonify({"error": "User already exists!"}), 409
        h = hashlib.sha256(data["password"].encode('utf-8'))
        password_hash = h.hexdigest()
        new_user = User(username=data["username"], password_hash=password_hash)
        db.add(new_user)
        db.commit()
        return jsonify({"success": "Created account!"}), 200

@app.post('/api/account/login')
def login_account():

    data = request.get_json()

    with sqlalchemy.orm.Session(engine) as db:
        user = db.scalar(
            sqlalchemy.select(User)
            .where(User.username == data["username"])
        )
        if user is None:
            return jsonify({"error": "User not found!"}), 404
        h = hashlib.sha256(data["password"].encode('utf-8'))
        password_hash = h.hexdigest()
        if user.password_hash != password_hash:
            return jsonify({"error": "Incorrect password!"}), 401
        session["user_id"] = user.user_id
        return jsonify({"success": "Logged in!"}), 200

@app.delete('/api/account/logout')
def logout_account():

    user_id = session.get("user_id", None)
    if user_id is None:
        return jsonify({"error": "Not logged in!"}), 401
    
    session.clear()
    return jsonify({"success": "Logged out!"}), 200

@app.put('/api/account/username')
def update_username():

    user_id = session.get("user_id", None)
    if user_id is None:
        return jsonify({"error": "Not logged in!"}), 401

    data = request.get_json()
    new_username = data["username"]

    with sqlalchemy.orm.Session(engine) as db:
        user = db.get(User, user_id)

        if user is None:
            return jsonify({"error": "User not found!"}), 404

        existing_user = db.scalar(
            sqlalchemy.select(User)
            .where(User.username == new_username)
        )

        if existing_user is not None:
            return jsonify({"error": "Username already exists!"}), 409

        user.username = new_username
        db.commit()

        return jsonify({"success": "Username updated!"}), 200

@app.get('/api/account/current')
def current_account():

    user_id = session.get("user_id", None)
    if user_id is None:
        return jsonify({"error": "Not logged in!"}), 401

    with sqlalchemy.orm.Session(engine) as db:
        user = db.get(User, user_id)
        if user is None:
            session.clear()
            return jsonify({"error": "Not logged in!"}), 401
        return jsonify({"user_id": user.user_id, "username": user.username}), 200

@app.delete('/api/account/delete')
def delete_account():

    user_id = session.get("user_id", None)
    if user_id is None:
        return jsonify({"error": "Not logged in!"}), 401
    
    with sqlalchemy.orm.Session(engine) as db:
        user = db.get(User, user_id)
        if user is None:
            return jsonify({"error": "User not found"}), 404 # Should never happen
        db.execute(
            sqlalchemy.delete(ProjectAssignment)
            .where(ProjectAssignment.user_id == user_id)
        )
        db.delete(user)
        db.commit()
        session.clear()
        return jsonify({"success": "Account deleted"}), 200

@app.get('/api/project/get')
def get_projects():

    user_id = session.get("user_id", None)
    if user_id is None:
        return jsonify({"error": "Not logged in!"}), 401
    
    with sqlalchemy.orm.Session(engine) as db:
        projects = db.execute(
            sqlalchemy.select(Project.project_id, Project.project_name)
            .join(ProjectAssignment, ProjectAssignment.project_id == Project.project_id)
            .where(ProjectAssignment.user_id == user_id)
        ).all()

    return jsonify([
        {"project_id": project_id, "project_name": project_name} for project_id, project_name in projects
    ]), 200

@app.get('/api/nodetypes/get')
def get_node_types():

    user_id = session.get("user_id", None)
    if user_id is None:
        return jsonify({"error": "Not logged in!"}), 401

    project_id = request.args.get("project_id", type=int)

    with sqlalchemy.orm.Session(engine) as db:

        assignment = db.get(ProjectAssignment, (user_id, project_id))
        if assignment is None:
            return jsonify({"error": "User not in project!"}), 403
        
        allowed_node_types = db.execute(
            sqlalchemy.select(AllowedNodeTypes.node_type, AllowedNodeTypes.max_cores)
            .where(AllowedNodeTypes.project_id == project_id)
        ).all()

    return jsonify([
        {"node_type": node_type, "max_cores": max_cores} for node_type, max_cores in allowed_node_types
    ]), 200


def max_interval_usage(intervals, start, end):
    points = {start}
    for s, _, _ in intervals:
        if start < s < end:
            points.add(s)

    all_cores = []

    for time in points:
        interval_cores = 0
        for s, e, c, in intervals:
            if (s <= time and time < e):
                interval_cores += c
        all_cores.append(interval_cores)

    return max(all_cores)

@app.post('/api/allocation/create')
def create_allocation():

    data = request.get_json()
    user_id = session.get("user_id", None)
    if user_id is None:
        return jsonify({"error": "Not logged in!"}), 401

    project_id = data["project_id"]
    node_type = data["node_type"]
    cores = data["cores"]

    now = int(time.time())
    start = data.get("start") # Case where we want to start imediately
    if start is None:
        start = now
    end = data["end"]


    with sqlalchemy.orm.Session(engine) as db:
        assignment = db.get(ProjectAssignment, (user_id, project_id))
        if assignment is None:
            return jsonify({"error": "User not in project!"}), 403

        node_type_obj = db.get(NodeType, node_type)
        if not node_type_obj:
            return jsonify({"error": "Invalid node type!"}), 404

        if cores <= 0:
            return jsonify({"error": "Invalid core parameters!"}), 400

        if (end <= start or start < now):
            return jsonify({"error": "Invalid time parameters!"}), 400

        allowed = db.get(AllowedNodeTypes, (project_id, node_type))
        if not allowed:
            return jsonify({"error": "Invalid compute resource for project id!"}), 403
        max_cores = allowed.max_cores

        project_allocs = db.execute(
            sqlalchemy.select(Allocation.start_time, Allocation.end_time, Allocation.cores)
            .join(ComputeNode, ComputeNode.node_id == Allocation.node_id)
            .where(
                Allocation.project_id == project_id,
                ComputeNode.node_type == node_type,
                Allocation.start_time < end,
                Allocation.end_time > start,
            )
        ).all()
        curr_max_cores = max_interval_usage(project_allocs, start, end)

        if ((curr_max_cores + cores) > max_cores):
            return jsonify({"error": f"Resouce limit of {max_cores} cores exceeded for {node_type}!"}), 409

        valid_nodes = db.execute(
            sqlalchemy.select(ComputeNode.node_id, ComputeNode.cores)
            .where(ComputeNode.node_type == node_type)
        ).all()
        if len(valid_nodes) == 0:
            return jsonify({"error": f"No nodes of type {node_type}"}), 404

        best_node = (None, float("inf"))
        for node_id, node_cores in valid_nodes:
            if cores <= node_cores:
                all_allocations = db.execute(
                    sqlalchemy.select(Allocation.start_time, Allocation.end_time, Allocation.cores)
                    .where(
                        Allocation.node_id == node_id,
                        Allocation.start_time < end,
                        Allocation.end_time > start,
                    )
                ).all()
                used_cores = max_interval_usage(all_allocations, start, end)
                remaining = node_cores - (used_cores + cores)
                if (remaining >= 0 and remaining < best_node[1]):
                    best_node = (node_id, remaining)

        if best_node[0] is None:
            return jsonify({"error": f"No available resources with enough cores!"}), 409

        final_alloc = Allocation(project_id=project_id, node_id=best_node[0], cores=cores, start_time=start, end_time=end)
        
        db.add(final_alloc)
        db.commit()
        return jsonify({
            "success": "Allocated!", 
            "allocation_id": final_alloc.allocation_id}
        ), 201

@app.post('/api/allocation/delete')
def delete_allocation():

    data = request.get_json()
    user_id = session.get("user_id", None)
    if user_id is None:
        return jsonify({"error": "Not logged in!"}), 401

    with sqlalchemy.orm.Session(engine) as db:
        allocation = db.get(Allocation, data["allocation_id"])
        if allocation is None:
            return jsonify({"error": "Allocation not found!"}), 404

        project_id = allocation.project_id

        assignment = db.get(ProjectAssignment, (user_id, project_id))
        if assignment is None:
            return jsonify({"error": "User not in allocation project!"}), 403

        db.delete(allocation)
        db.commit()
        return jsonify({"success": "Allocation deleted"}), 200

@app.get('/api/allocation/get')
def get_allocations():

    user_id = session.get("user_id", None)
    if user_id is None:
        return jsonify({"error": "Not logged in!"}), 401

    project_id = request.args.get("project_id", type=int)

    with sqlalchemy.orm.Session(engine) as db:

        assignment = db.get(ProjectAssignment, (user_id, project_id))
        if assignment is None:
            return jsonify({"error": "User not in project!"}), 403

        allocations = db.execute(
            sqlalchemy.select(Allocation.allocation_id, Allocation.node_id, Allocation.cores, Allocation.start_time, Allocation.end_time)
            .where(Allocation.project_id == project_id)
        ).all()

        return jsonify([{
            "allocation_id": allocation_id,
            "node_type": db.get(ComputeNode, node_id).node_type,
            "node_id": node_id,
            "cores": cores,
            "start_time": start_time,
            "end_time": end_time
        } for allocation_id, node_id, cores, start_time, end_time in allocations ]), 200

if __name__ == '__main__':
    app.run(debug=True, port=8080)