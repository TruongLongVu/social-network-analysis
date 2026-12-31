import os
import atexit
import hashlib
from html import escape
from html.parser import HTMLParser
import re
import secrets
import sys
from threading import Lock
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4
import unicodedata
from urllib.parse import urlsplit

from flask import Flask, g, jsonify, request, send_from_directory, session
from neo4j import GraphDatabase
from neo4j.exceptions import ConstraintError
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.security import check_password_hash, generate_password_hash

APP_DIR = Path(__file__).parent
app = Flask(__name__, static_folder="static")

def persistent_secret_key():
    configured = os.getenv("FLASK_SECRET_KEY")
    if configured:
        return configured
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    key_path = Path(app.instance_path) / "secret_key"
    if key_path.exists():
        return key_path.read_text(encoding="utf-8").strip()
    key = secrets.token_hex(32)
    try:
        with key_path.open("x", encoding="utf-8") as secret_file:
            secret_file.write(key)
    except FileExistsError:
        return key_path.read_text(encoding="utf-8").strip()
    return key

app.config.update(
    SECRET_KEY=persistent_secret_key(),
    PERMANENT_SESSION_LIFETIME=timedelta(days=14),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=6 * 1024 * 1024,
)

_GRAPH_DRIVER = None
_ACCOUNT_CREATE_LOCK = Lock()

class ApiError(Exception):
    def __init__(self, message, status=400):
        self.message, self.status = message, status

def graph_driver():
    global _GRAPH_DRIVER
    if _GRAPH_DRIVER is not None:
        return _GRAPH_DRIVER
    uri = os.getenv("MEMGRAPH_URI", "bolt://127.0.0.1:7687")
    user = os.getenv("MEMGRAPH_USER", "")
    _GRAPH_DRIVER = GraphDatabase.driver(uri, auth=(user, os.getenv("MEMGRAPH_PASSWORD", "")) if user else None)
    return _GRAPH_DRIVER

def close_graph_driver():
    global _GRAPH_DRIVER
    if _GRAPH_DRIVER is not None:
        _GRAPH_DRIVER.close()
        _GRAPH_DRIVER = None

atexit.register(close_graph_driver)

def run(query, **parameters):
    with graph_driver().session() as database_session:
        return [record.data() for record in database_session.run(query, parameters)]

def write_transaction(work):
    with graph_driver().session() as database_session:
        return database_session.execute_write(work)

def current_user():
    if hasattr(g, "current_user"):
        return g.current_user
    account_id = session.get("account_id")
    if not account_id:
        raise ApiError("Vui lòng đăng nhập.", 401)
    rows = run("""MATCH (account:Account {accountId: $account_id, active: true})
        OPTIONAL MATCH (account)-[:HAS_PROFILE]->(person:Person)
        RETURN account.accountId AS account_id, account.username AS username, account.role AS role, person.id AS person_id""", account_id=account_id)
    if not rows:
        session.clear()
        raise ApiError("Phiên đăng nhập đã hết hạn.", 401)
    if rows[0]["role"] == "USER" and rows[0]["person_id"] is None:
        raise ApiError("Tài khoản chưa có hồ sơ người dùng.", 403)
    rows[0]["name"] = "Quản trị viên" if rows[0]["role"] == "ADMIN" else public_name(rows[0]["person_id"])
    g.current_user = rows[0]
    return g.current_user

def require_admin():
    actor = current_user()
    if actor["role"] != "ADMIN":
        raise ApiError("Bạn không có quyền thực hiện thao tác này.", 403)
    return actor

def require_actor(person_id):
    actor = current_user()
    if actor["role"] != "USER" or actor["person_id"] != person_id:
        raise ApiError("Bạn không thể thao tác thay tài khoản khác.", 403)
    return actor

def create_notification(recipient_id, actor_id, event_type, message, target_id="", actor_name=None, event_key=None, tx=None):
    if recipient_id is None or actor_id is None or recipient_id == actor_id:
        return
    event_key = event_key or str(uuid4())
    query = """MATCH (recipient:Person {id: $recipient_id}), (actor:Person {id: $actor_id})
        MERGE (notification:Notification {eventKey: $event_key})
        ON CREATE SET notification.notificationId = $notification_id,
          notification.type = $event_type, notification.message = $message,
          notification.actorId = $actor_id, notification.actorName = $actor_name,
          notification.targetId = $target_id, notification.createdAt = $created_at,
          notification.read = false
        ON MATCH SET notification.type = $event_type,
          notification.message = $message, notification.actorId = $actor_id,
          notification.actorName = $actor_name, notification.targetId = $target_id,
          notification.createdAt = $created_at, notification.read = false
        MERGE (notification)-[:FOR]->(recipient)
        RETURN notification.notificationId AS id"""
    parameters = dict(recipient_id=recipient_id, actor_id=actor_id, event_key=event_key,
        notification_id=str(uuid4()), event_type=event_type, message=message,
        actor_name=actor_name or public_name(actor_id), target_id=str(target_id or ""),
        created_at=datetime.now(timezone.utc).isoformat())
    if tx is None:
        run(query, **parameters)
    else:
        tx.run(query, parameters).consume()

def sync_pending_request_notifications(recipient_id):
    pending = run("""MATCH (sender:Person)-[request:FRIEND_REQUEST {status: 'PENDING'}]->(recipient:Person {id: $recipient_id})
        OPTIONAL MATCH (existing:Notification)-[:FOR]->(recipient)
        WHERE existing.type = 'FRIEND_REQUEST' AND existing.actorId = sender.id
        WITH sender, request, existing WHERE existing IS NULL
        RETURN sender.id AS sender_id, request.createdAt AS created_at""",
        recipient_id=recipient_id)
    if not pending:
        return
    names = public_names([row["sender_id"] for row in pending])
    records = [{"event_key": f"FRIEND_REQUEST:{row['sender_id']}:{recipient_id}",
        "notification_id": str(uuid4()), "sender_id": row["sender_id"],
        "recipient_id": recipient_id, "actor_name": names[row["sender_id"]],
        "message": f"{names[row['sender_id']]} đã gửi lời mời kết bạn.",
        "target_id": str(row["sender_id"]), "created_at": row["created_at"]}
        for row in pending]
    run("""UNWIND $records AS record
        MATCH (sender:Person {id: record.sender_id}), (recipient:Person {id: record.recipient_id})
        MERGE (notification:Notification {eventKey: record.event_key})
        ON CREATE SET notification.notificationId = record.notification_id,
          notification.type = 'FRIEND_REQUEST', notification.message = record.message,
          notification.actorId = record.sender_id, notification.actorName = record.actor_name,
          notification.targetId = record.target_id, notification.createdAt = record.created_at,
          notification.read = false
        MERGE (notification)-[:FOR]->(recipient)""", records=records)

@app.before_request
def protect_api():
    if request.path.startswith("/api/") and request.path not in ("/api/auth/login", "/api/auth/me"):
        actor = current_user()
        if actor["role"] == "ADMIN":
            allowed = (request.path.startswith("/api/admin/") or
                       request.path in ("/api/auth/logout", "/api/people/search") or
                       (request.method == "DELETE" and request.path.startswith("/api/posts/")))
            if not allowed:
                raise ApiError("Chức năng này chỉ dành cho người dùng.", 403)

@app.post("/api/auth/login")
def login():
    body = request.get_json(silent=True) or {}
    username = str(body.get("username") or "").strip().lower()
    password = str(body.get("password") or "")
    rows = run("""MATCH (account:Account {username: $username, active: true})
        OPTIONAL MATCH (account)-[:HAS_PROFILE]->(person:Person)
        RETURN account.accountId AS account_id, account.passwordHash AS password_hash,
          account.role AS role, person.id AS person_id""", username=username)
    if not rows or not check_password_hash(rows[0]["password_hash"], password):
        raise ApiError("Tên đăng nhập hoặc mật khẩu không đúng.", 401)
    session.clear()
    session["account_id"] = rows[0]["account_id"]
    session.permanent = True
    return jsonify(ok=True, user=current_user())

@app.get("/api/auth/me")
def me():
    return jsonify(ok=True, user=current_user())

@app.post("/api/auth/logout")
def logout():
    session.clear()
    return jsonify(ok=True)

def seed_account(username, password, role, person_id):
    if len(password) < 8:
        raise ValueError("Mật khẩu mẫu phải có ít nhất 8 ký tự.")
    if role == "ADMIN":
        run("""MERGE (account:Account {username: $username})
            ON CREATE SET account.accountId = $account_id, account.passwordHash = $password_hash,
              account.role = 'ADMIN', account.active = true
            SET account.role = 'ADMIN'""", username=username, account_id=str(uuid4()),
            password_hash=generate_password_hash(password))
        run("""MATCH (account:Account {username: $username})-[link:HAS_PROFILE]->(:Person)
            DELETE link""", username=username)
        return
    run("""MATCH (person:Person {id: $person_id})
        MERGE (account:Account {username: $username})
        ON CREATE SET account.accountId = $account_id, account.passwordHash = $password_hash,
          account.role = $role, account.active = true
        MERGE (account)-[:HAS_PROFILE]->(person)""", username=username, account_id=str(uuid4()),
        password_hash=generate_password_hash(password), role=role, person_id=person_id)

def seed_remaining_people():
    password = os.getenv("IMPORTED_USER_PASSWORD", "12345678")
    if len(password) < 8:
        raise ValueError("Mật khẩu mẫu cho người dùng cần ít nhất 8 ký tự.")
    existing = {row["id"] for row in run("""MATCH (:Account {role: 'USER'})-[:HAS_PROFILE]->(person:Person)
        RETURN person.id AS id""")}
    people = [row["id"] for row in run("MATCH (person:Person) RETURN person.id AS id ORDER BY id")]
    password_hash = generate_password_hash(password)
    created = 0
    for start in range(0, len(people), 100):
        records = []
        for person_id in people[start:start + 100]:
            if person_id in existing:
                continue
            suffix = hashlib.sha256(f"circle-person:{person_id}".encode()).hexdigest()[:12]
            records.append({"person_id": person_id, "username": f"circle_{suffix}", "account_id": str(uuid4())})
        if records:
            run("""UNWIND $records AS record
                MATCH (person:Person {id: record.person_id})
                CREATE (account:Account {accountId: record.account_id,
                  username: record.username, passwordHash: $password_hash,
                  role: 'USER', active: true, generated: true})
                CREATE (account)-[:HAS_PROFILE]->(person)""",
                records=records, password_hash=password_hash)
            created += len(records)
    return created

def normalize_generated_usernames():
    rows = run("""MATCH (account:Account)-[:HAS_PROFILE]->(person:Person)
        RETURN account.accountId AS account_id, account.username AS username,
          account.generated AS generated, person.id AS person_id ORDER BY person_id""")
    taken = {row["username"] for row in rows if not row["generated"]}
    updates = []
    for row in rows:
        if not row["generated"]:
            continue
        base = re.sub(r"[^a-z0-9]+", "", fold_name(public_name(row["person_id"])))
        candidate = base
        suffix = 2
        while candidate in taken:
            candidate = f"{base}{suffix}"
            suffix += 1
        taken.add(candidate)
        if row["username"] != candidate:
            updates.append({"account_id": row["account_id"], "username": candidate})
    for start in range(0, len(updates), 100):
        run("""UNWIND $updates AS item MATCH (account:Account {accountId: item.account_id})
            SET account.username = item.username""", updates=updates[start:start + 100])
    return len(updates)

def sync_search_metadata():
    people = run("MATCH (person:Person) RETURN person.id AS id, person.displayName AS display_name")
    person_updates = []
    for row in people:
        person_id = int(row["id"])
        display_name = row["display_name"] if person_id >= 4039 else generated_public_name(person_id)
        if display_name:
            person_updates.append({"id": person_id, "search_name": fold_name(display_name)})
    for start in range(0, len(person_updates), 250):
        run("""UNWIND $updates AS item MATCH (person:Person {id: item.id})
            SET person.searchName = item.search_name""", updates=person_updates[start:start + 250])

    posts = run("MATCH (post:Post) RETURN post.postId AS id, post.content AS content")
    post_updates = [{"id": row["id"], "search_text": fold_name(plain_text(row["content"]))}
                    for row in posts]
    for start in range(0, len(post_updates), 250):
        run("""UNWIND $updates AS item MATCH (post:Post {postId: item.id})
            SET post.searchText = item.search_text""", updates=post_updates[start:start + 250])
    return len(person_updates), len(post_updates)

def as_int(value, label):
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ApiError(f"{label} phải là một số nguyên.")

SURNAMES = ("Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Vũ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương")
MIDDLE_NAMES = ("Minh", "Ngọc", "Gia", "Quốc", "Thanh", "Thảo", "Bảo", "Phương", "Tuấn", "Hải", "Khánh", "Anh", "Đức", "Hoàng", "Kim", "Xuân", "Nhật", "Thiên", "Trọng", "Tường")
GIVEN_NAMES = ("An", "Anh", "Bảo", "Bình", "Châu", "Dũng", "Duy", "Hà", "Hải", "Hân", "Hạnh", "Hiếu", "Huy", "Khang", "Khánh", "Kiên", "Lan", "Linh", "Long", "Mai", "Minh", "My", "Nam", "Ngân", "Ngọc", "Phong", "Phúc", "Quân", "Quỳnh", "Sơn", "Tâm", "Thảo", "Thắng", "Trang", "Trí", "Trung", "Tú", "Tuấn", "Vy", "Yến")

def generated_public_name(person_id):
    number = int(person_id)
    family = SURNAMES[number % len(SURNAMES)]
    middle = MIDDLE_NAMES[(number // len(SURNAMES)) % len(MIDDLE_NAMES)]
    given = GIVEN_NAMES[(number // (len(SURNAMES) * len(MIDDLE_NAMES))) % len(GIVEN_NAMES)]
    return f"{family} {middle} {given}"

def public_name(person_id):
    number = int(person_id)
    if number >= 4039:
        rows = run("MATCH (person:Person {id: $person_id}) RETURN person.displayName AS name", person_id=number)
        if rows and rows[0]["name"]:
            return rows[0]["name"]
    return generated_public_name(number)

def public_names(person_ids, known_names=None):
    ids = list(dict.fromkeys(int(person_id) for person_id in person_ids if person_id is not None))
    stored_names = {int(person_id): name for person_id, name in (known_names or {}).items() if name}
    stored_ids = [person_id for person_id in ids if person_id >= 4039 and person_id not in stored_names]
    if stored_ids:
        stored_names = {row["id"]: row["name"] for row in run(
            "MATCH (person:Person) WHERE person.id IN $ids RETURN person.id AS id, person.displayName AS name",
            ids=stored_ids)}
    return {person_id: (stored_names.get(person_id) or f"Người dùng {person_id}")
            if person_id >= 4039 else public_name(person_id) for person_id in ids}

def name_rows(rows, key="id"):
    names = public_names([row.get(key) for row in rows])
    for row in rows:
        if row.get(key) is not None:
            row["name"] = names[row[key]]
    return rows

def fold_name(value):
    value = unicodedata.normalize("NFD", value.casefold().replace("đ", "d"))
    return "".join(char for char in value if unicodedata.category(char) != "Mn")

@app.get("/api/people/search")
def search_people():
    term = (request.args.get("q") or "").strip()
    actor = current_user()
    viewer_id = actor["person_id"]
    if len(term) < 2 or len(term) > 80:
        raise ApiError("Nhập từ 2 đến 80 ký tự để tìm kiếm.")
    available_only = actor["role"] == "ADMIN" and request.args.get("available_only") == "1"
    matches = run("""MATCH (person:Person)
        OPTIONAL MATCH (account:Account {role: 'USER'})-[:HAS_PROFILE]->(person)
        WITH person, collect(account) AS accounts
        WHERE coalesce(person.searchName, '') CONTAINS $term
          AND ($viewer_id IS NULL OR person.id <> $viewer_id)
          AND (NOT $available_only OR size(accounts) = 0)
        RETURN person.id AS id, person.displayName AS display_name
        ORDER BY id LIMIT 30""", term=fold_name(term), viewer_id=viewer_id,
        available_only=available_only)
    names = public_names([row["id"] for row in matches],
                         {row["id"]: row["display_name"] for row in matches})
    for row in matches:
        row["name"] = names[row["id"]]
        row.pop("display_name", None)
    if matches and actor["role"] == "USER":
        states = run("""MATCH (viewer:Person {id: $viewer_id})
            MATCH (candidate:Person) WHERE candidate.id IN $ids
            OPTIONAL MATCH (viewer)-[friend:FRIEND]-(candidate)
            OPTIONAL MATCH (viewer)-[sent:FRIEND_REQUEST {status: 'PENDING'}]->(candidate)
            OPTIONAL MATCH (candidate)-[received:FRIEND_REQUEST {status: 'PENDING'}]->(viewer)
            RETURN candidate.id AS id, count(DISTINCT friend) > 0 AS friends,
              count(DISTINCT sent) > 0 AS sent, count(DISTINCT received) > 0 AS received""",
            viewer_id=viewer_id, ids=[item["id"] for item in matches])
        by_id = {row["id"]: row for row in states}
        for item in matches:
            item.update(by_id.get(item["id"], {}))
    return jsonify(ok=True, items=matches)

def required_text(value, label, limit):
    content = str(value or "").strip()
    if not content or len(content) > limit:
        raise ApiError(f"{label} phải có từ 1 đến {limit} ký tự.")
    return content

RICH_TAGS = {"p", "br", "h1", "h2", "h3", "div", "span", "strong", "b", "em", "i", "u", "s",
             "a", "ul", "ol", "li", "blockquote", "table", "thead", "tbody", "tr", "th", "td", "img"}
RICH_VOID_TAGS = {"br", "img"}
RICH_DROP_TAGS = {"script", "style", "iframe", "object", "svg", "math"}
UPLOAD_IMAGE_RE = re.compile(r"^/static/uploads/[a-f0-9]{32}\.(?:png|jpg|gif|webp)$")

class RichHtmlSanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.output = []
        self.open_tags = []
        self.drop_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in RICH_DROP_TAGS:
            self.drop_depth += 1
            return
        if self.drop_depth or tag not in RICH_TAGS:
            return
        attr_map = dict(attrs)
        safe_attrs = []
        if tag == "a":
            href = str(attr_map.get("href") or "").strip()
            parsed = urlsplit(href)
            if parsed.scheme in ("http", "https", "mailto") and (parsed.scheme == "mailto" or parsed.netloc):
                safe_attrs.append(("href", href))
                safe_attrs.append(("target", "_blank"))
                safe_attrs.append(("rel", "noopener noreferrer"))
        elif tag == "img":
            src = str(attr_map.get("src") or "")
            if not UPLOAD_IMAGE_RE.fullmatch(src):
                return
            safe_attrs.append(("src", src))
            if attr_map.get("alt"):
                safe_attrs.append(("alt", str(attr_map["alt"])[:200]))
            for dimension in ("width", "height"):
                if str(attr_map.get(dimension, "")).isdigit():
                    safe_attrs.append((dimension, str(min(int(attr_map[dimension]), 1600))))
        style = str(attr_map.get("style") or "")
        alignment = re.fullmatch(r"\s*text-align\s*:\s*(left|center|right|justify)\s*;?\s*", style, re.I)
        if alignment and tag in {"p", "div", "h1", "h2", "h3", "blockquote", "td", "th"}:
            safe_attrs.append(("style", f"text-align: {alignment.group(1).lower()}"))
        attrs_text = "".join(f' {name}="{escape(value, quote=True)}"' for name, value in safe_attrs)
        self.output.append(f"<{tag}{attrs_text}>")
        if tag not in RICH_VOID_TAGS:
            self.open_tags.append(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in RICH_VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if tag in RICH_DROP_TAGS and self.drop_depth:
            self.drop_depth -= 1
            return
        if self.drop_depth or tag not in self.open_tags:
            return
        index = len(self.open_tags) - 1 - self.open_tags[::-1].index(tag)
        for open_tag in reversed(self.open_tags[index:]):
            self.output.append(f"</{open_tag}>")
        del self.open_tags[index:]

    def handle_data(self, data):
        if not self.drop_depth:
            self.output.append(escape(data))

    def get_html(self):
        for tag in reversed(self.open_tags):
            self.output.append(f"</{tag}>")
        self.open_tags.clear()
        return "".join(self.output).strip()

class PlainTextExtractor(HTMLParser):
    BLOCK_TAGS = {"p", "div", "h1", "h2", "h3", "blockquote", "li", "tr", "br"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCK_TAGS:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in self.BLOCK_TAGS:
            self.parts.append(" ")

    def handle_data(self, data):
        self.parts.append(data)

def plain_text(value):
    extractor = PlainTextExtractor()
    extractor.feed(str(value or ""))
    return " ".join("".join(extractor.parts).split())

def sanitized_post_content(value):
    raw = str(value or "")
    if len(raw) > 20000:
        raise ApiError("Nội dung sau định dạng quá dài.")
    sanitizer = RichHtmlSanitizer()
    sanitizer.feed(raw)
    content = sanitizer.get_html()
    text = plain_text(content)
    if not text and "<img " not in content:
        raise ApiError("Nội dung bài viết không được để trống.")
    if len(text) > 2000:
        raise ApiError("Nội dung bài viết tối đa 2.000 ký tự.")
    return content

def person_or_404(person_id):
    rows = run("""MATCH (person:Person {id: $person_id}) OPTIONAL MATCH (person)-[:FRIEND]-(friend:Person) RETURN person.id AS id, count(DISTINCT friend) AS friend_count""", person_id=person_id)
    if not rows or rows[0]["id"] is None:
        raise ApiError(f"Không tìm thấy người dùng {person_id}.", 404)
    return rows[0]

@app.errorhandler(ApiError)
def known_error(error):
    return jsonify(ok=False, message=error.message), error.status

@app.errorhandler(RequestEntityTooLarge)
def oversized_request(error):
    return jsonify(ok=False, message="Tệp tải lên vượt quá giới hạn 5 MB."), 413

@app.errorhandler(Exception)
def unknown_error(error):
    app.logger.exception(error)
    return jsonify(ok=False, message="Không thể tải dữ liệu. Vui lòng thử lại sau."), 503

@app.get("/")
def home():
    return send_from_directory(APP_DIR / "static", "index.html")

@app.get("/api/health")
def health():
    return jsonify(ok=True, people=run("MATCH (person:Person) RETURN count(person) AS people")[0]["people"])

@app.get("/api/overview")
def overview():
    rows = run("""MATCH (person:Person) WITH count(person) AS people MATCH ()-[friendship:FRIEND]-() WITH people, count(DISTINCT friendship) AS friendships OPTIONAL MATCH ()-[pending:FRIEND_REQUEST {status: 'PENDING'}]->() RETURN people, friendships, count(pending) AS pending_requests""")
    return jsonify(ok=True, **rows[0])

@app.get("/api/person/<int:person_id>")
def person(person_id):
    require_actor(person_id)
    profile = person_or_404(person_id)
    profile["name"] = public_name(person_id)
    return jsonify(ok=True, profile=profile,
        friends=name_rows(run("""MATCH (:Person {id: $person_id})-[:FRIEND]-(friend:Person) RETURN friend.id AS id ORDER BY id LIMIT 30""", person_id=person_id)),
        inbound=name_rows(run("""MATCH (sender:Person)-[request:FRIEND_REQUEST {status: 'PENDING'}]->(:Person {id: $person_id}) RETURN sender.id AS id, request.createdAt AS created_at ORDER BY created_at DESC""", person_id=person_id)),
        outbound=name_rows(run("""MATCH (:Person {id: $person_id})-[request:FRIEND_REQUEST {status: 'PENDING'}]->(receiver:Person) RETURN receiver.id AS id, request.createdAt AS created_at ORDER BY created_at DESC""", person_id=person_id)))

@app.get("/api/notifications")
def notifications():
    actor = current_user()
    if actor["role"] != "USER":
        raise ApiError("Thông báo chỉ dành cho tài khoản người dùng.", 403)
    sync_pending_request_notifications(actor["person_id"])
    rows = run("""MATCH (person:Person {id: $person_id})
        OPTIONAL MATCH (notification:Notification)-[:FOR]->(person)
        RETURN notification.notificationId AS id, notification.type AS type,
          notification.message AS message, notification.actorId AS actor_id,
          notification.actorName AS actor_name, notification.targetId AS target_id,
          notification.createdAt AS created_at, notification.read AS read
        ORDER BY notification.createdAt DESC LIMIT 30""",
        person_id=actor["person_id"])
    items = [row for row in rows if row["id"] is not None]
    unread = run("""MATCH (notification:Notification)-[:FOR]->(:Person {id: $person_id})
        WHERE notification.read <> true RETURN count(notification) AS unread_count""",
        person_id=actor["person_id"])
    return jsonify(ok=True, items=items, unread_count=unread[0]["unread_count"] if unread else 0)

@app.post("/api/notifications/<notification_id>/read")
def mark_notification_read(notification_id):
    actor = current_user()
    if actor["role"] != "USER":
        raise ApiError("Thông báo chỉ dành cho tài khoản người dùng.", 403)
    rows = run("""MATCH (notification:Notification {notificationId: $notification_id})-[:FOR]->(:Person {id: $person_id})
        SET notification.read = true RETURN notification.notificationId AS id""",
        notification_id=notification_id, person_id=actor["person_id"])
    if not rows:
        raise ApiError("Không tìm thấy thông báo.", 404)
    return jsonify(ok=True)

@app.post("/api/notifications/read-all")
def mark_all_notifications_read():
    actor = current_user()
    if actor["role"] != "USER":
        raise ApiError("Thông báo chỉ dành cho tài khoản người dùng.", 403)
    rows = run("""MATCH (notification:Notification)-[:FOR]->(:Person {id: $person_id})
        WHERE notification.read <> true
        SET notification.read = true RETURN count(notification) AS updated""",
        person_id=actor["person_id"])
    return jsonify(ok=True, updated=rows[0]["updated"] if rows else 0)

@app.get("/api/person/<int:person_id>/recommendations")
def recommendations(person_id):
    require_actor(person_id)
    person_or_404(person_id)
    rows = run("""MATCH (person:Person {id: $person_id})-[:FRIEND]-(mutual:Person)-[:FRIEND]-(candidate:Person) WHERE candidate <> person OPTIONAL MATCH (person)-[direct:FRIEND]-(candidate) OPTIONAL MATCH (person)-[outgoing:FRIEND_REQUEST {status: 'PENDING'}]->(candidate) OPTIONAL MATCH (candidate)-[incoming:FRIEND_REQUEST {status: 'PENDING'}]->(person) WITH candidate, count(DISTINCT mutual) AS mutual_friends, direct, outgoing, incoming WHERE direct IS NULL RETURN candidate.id AS id, mutual_friends, outgoing IS NOT NULL AS sent, incoming IS NOT NULL AS received ORDER BY mutual_friends DESC, id ASC LIMIT 12""", person_id=person_id)
    return jsonify(ok=True, items=name_rows(rows))

@app.get("/api/feed")
def feed():
    viewer_id = current_user()["person_id"]
    person_or_404(viewer_id)
    rows = run("""MATCH (author:Person)-[:POSTED]->(post:Post)
        WITH author, post ORDER BY post.createdAt DESC LIMIT 30
        OPTIONAL MATCH (liker:Person)-[like:LIKED]->(post)
        WITH author, post, count(DISTINCT like) AS like_count, count(DISTINCT CASE WHEN liker.id = $viewer_id THEN like END) > 0 AS liked
        OPTIONAL MATCH (:Person)-[:WROTE]->(comment:Comment)-[:ON_POST]->(post)
        RETURN author.id AS author_id, post.postId AS post_id, post.content AS content,
          post.createdAt AS created_at, like_count, liked, count(DISTINCT comment) AS comment_count
        ORDER BY created_at DESC""", viewer_id=viewer_id)
    names = public_names([row["author_id"] for row in rows])
    for row in rows:
        row["author_name"] = names[row["author_id"]]
    return jsonify(ok=True, items=rows)

@app.post("/api/posts")
def create_post():
    body = request.get_json(silent=True) or {}
    author_id = as_int(body.get("author_id"), "Người đăng")
    require_actor(author_id)
    content = sanitized_post_content(body.get("content"))
    post_id, timestamp = str(uuid4()), datetime.now(timezone.utc).isoformat()
    rows = run("""MATCH (author:Person {id: $author_id})
        CREATE (post:Post {postId: $post_id, content: $content, searchText: $search_text, createdAt: $timestamp, source: 'WEB_DEMO'})
        CREATE (author)-[:POSTED]->(post) RETURN post.postId AS post_id""",
        author_id=author_id, post_id=post_id, content=content,
        search_text=fold_name(plain_text(content)), timestamp=timestamp)
    if not rows: raise ApiError("Không tìm thấy người đăng.", 404)
    check = run("MATCH (:Person)-[:POSTED]->(post:Post {postId: $post_id}) RETURN count(post) AS saved_posts", post_id=post_id)[0]
    return jsonify(ok=True, message="Đã đăng bài viết.", verification=check, post_id=post_id)

@app.post("/api/uploads/images")
def upload_post_image():
    actor = current_user()
    if actor["role"] != "USER":
        raise ApiError("Chỉ người dùng mới có thể tải ảnh lên.", 403)
    image = request.files.get("image")
    if image is None:
        raise ApiError("Chưa chọn ảnh để tải lên.")
    data = image.stream.read(5 * 1024 * 1024 + 1)
    if len(data) > 5 * 1024 * 1024:
        raise ApiError("Ảnh tải lên tối đa 5 MB.", 413)
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        extension = "png"
    elif data.startswith(b"\xff\xd8\xff"):
        extension = "jpg"
    elif data[:6] in (b"GIF87a", b"GIF89a"):
        extension = "gif"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        extension = "webp"
    else:
        raise ApiError("Chỉ chấp nhận ảnh PNG, JPEG, GIF hoặc WebP.")
    filename = f"{uuid4().hex}.{extension}"
    upload_dir = APP_DIR / "static" / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    (upload_dir / filename).write_bytes(data)
    return jsonify(ok=True, url=f"/static/uploads/{filename}")

@app.post("/api/posts/<post_id>/like")
def like_post(post_id):
    body = request.get_json(silent=True) or {}
    person_id = as_int(body.get("person_id"), "Người thích")
    actor = require_actor(person_id)
    timestamp = datetime.now(timezone.utc).isoformat()
    def save_like(tx):
        rows = tx.run("""MATCH (person:Person {id: $person_id}), (author:Person)-[:POSTED]->(post:Post {postId: $post_id})
            MERGE (person)-[like:LIKED]->(post)
            ON CREATE SET like.createdAt = $timestamp
            RETURN like.createdAt AS created_at, author.id AS author_id""",
            person_id=person_id, post_id=post_id, timestamp=timestamp).data()
        if not rows:
            return None
        if rows[0]["created_at"] == timestamp:
            create_notification(rows[0]["author_id"], person_id, "POST_LIKE",
                f"{actor['name']} đã thích bài viết của bạn.", post_id, actor["name"],
                f"POST_LIKE:{person_id}:{post_id}", tx=tx)
        check = tx.run("MATCH (:Person {id: $person_id})-[like:LIKED]->(:Post {postId: $post_id}) RETURN count(like) AS saved_likes",
            person_id=person_id, post_id=post_id).single().data()
        return check
    check = write_transaction(save_like)
    if check is None: raise ApiError("Không tìm thấy bài viết hoặc người dùng.", 404)
    return jsonify(ok=True, message="Đã thích bài viết.", verification=check)

@app.get("/api/posts/<post_id>/comments")
def comments(post_id):
    rows = run("""MATCH (author:Person)-[:WROTE]->(comment:Comment)-[:ON_POST]->(:Post {postId: $post_id})
        RETURN author.id AS author_id, comment.commentId AS comment_id,
          comment.content AS content, comment.createdAt AS created_at
        ORDER BY created_at ASC LIMIT 100""", post_id=post_id)
    return jsonify(ok=True, items=name_rows(rows, "author_id"))

@app.post("/api/posts/<post_id>/comments")
def create_comment(post_id):
    body = request.get_json(silent=True) or {}
    author_id = as_int(body.get("author_id"), "Người bình luận")
    actor = require_actor(author_id)
    content = required_text(body.get("content"), "Nội dung bình luận", 1000)
    comment_id, timestamp = str(uuid4()), datetime.now(timezone.utc).isoformat()
    def save_comment(tx):
        rows = tx.run("""MATCH (author:Person {id: $author_id}), (post:Post {postId: $post_id})
            MATCH (owner:Person)-[:POSTED]->(post)
            CREATE (comment:Comment {commentId: $comment_id, content: $content, createdAt: $timestamp, source: 'WEB_DEMO'})
            CREATE (author)-[:WROTE]->(comment) CREATE (comment)-[:ON_POST]->(post)
            RETURN comment.commentId AS comment_id, owner.id AS owner_id""",
            author_id=author_id, post_id=post_id, comment_id=comment_id,
            content=content, timestamp=timestamp).data()
        if not rows:
            return None
        create_notification(rows[0]["owner_id"], author_id, "POST_COMMENT",
            f"{actor['name']} đã bình luận về bài viết của bạn.", post_id, actor["name"],
            f"POST_COMMENT:{comment_id}", tx=tx)
        return tx.run("MATCH (:Person)-[:WROTE]->(comment:Comment {commentId: $comment_id})-[:ON_POST]->(:Post) RETURN count(comment) AS saved_comments",
            comment_id=comment_id).single().data()
    check = write_transaction(save_comment)
    if check is None: raise ApiError("Không tìm thấy bài viết hoặc người dùng.", 404)
    return jsonify(ok=True, message="Đã gửi bình luận.", verification=check)

@app.put("/api/posts/<post_id>")
def edit_post(post_id):
    actor = current_user()
    content = sanitized_post_content((request.get_json(silent=True) or {}).get("content"))
    rows = run("""MATCH (author:Person)-[:POSTED]->(post:Post {postId: $post_id})
        WHERE author.id = $person_id OR $is_admin
        SET post.content = $content, post.searchText = $search_text, post.updatedAt = $timestamp
        RETURN post.postId AS post_id""", post_id=post_id, person_id=actor["person_id"],
        is_admin=actor["role"] == "ADMIN", content=content,
        search_text=fold_name(plain_text(content)), timestamp=datetime.now(timezone.utc).isoformat())
    if not rows: raise ApiError("Không tìm thấy bài viết hoặc bạn không có quyền sửa.", 404)
    return jsonify(ok=True, message="Đã cập nhật bài viết.")

@app.delete("/api/posts/<post_id>")
def delete_post(post_id):
    actor = current_user()
    def remove_post(tx):
        rows = tx.run("""MATCH (author:Person)-[:POSTED]->(post:Post {postId: $post_id})
            WHERE author.id = $person_id OR $is_admin RETURN post.postId AS post_id""",
            post_id=post_id, person_id=actor["person_id"], is_admin=actor["role"] == "ADMIN").data()
        if not rows:
            return False
        tx.run("""MATCH (comment:Comment)-[:ON_POST]->(:Post {postId: $post_id})
            DETACH DELETE comment""", post_id=post_id).consume()
        tx.run("MATCH (post:Post {postId: $post_id}) DETACH DELETE post", post_id=post_id).consume()
        return True
    if not write_transaction(remove_post): raise ApiError("Không tìm thấy bài viết hoặc bạn không có quyền xóa.", 404)
    return jsonify(ok=True, message="Đã xóa bài viết.")

@app.put("/api/comments/<comment_id>")
def edit_comment(comment_id):
    actor = current_user()
    content = required_text((request.get_json(silent=True) or {}).get("content"), "Nội dung bình luận", 1000)
    rows = run("""MATCH (author:Person)-[:WROTE]->(comment:Comment {commentId: $comment_id})
        WHERE author.id = $person_id OR $is_admin
        SET comment.content = $content, comment.updatedAt = $timestamp
        RETURN comment.commentId AS comment_id""", comment_id=comment_id,
        person_id=actor["person_id"], is_admin=actor["role"] == "ADMIN",
        content=content, timestamp=datetime.now(timezone.utc).isoformat())
    if not rows: raise ApiError("Không tìm thấy bình luận hoặc bạn không có quyền sửa.", 404)
    return jsonify(ok=True, message="Đã cập nhật bình luận.")

@app.delete("/api/comments/<comment_id>")
def delete_comment(comment_id):
    actor = current_user()
    rows = run("""MATCH (author:Person)-[:WROTE]->(comment:Comment {commentId: $comment_id})
        WHERE author.id = $person_id OR $is_admin
        DETACH DELETE comment RETURN count(comment) AS removed""", comment_id=comment_id,
        person_id=actor["person_id"], is_admin=actor["role"] == "ADMIN")
    if not rows or rows[0]["removed"] == 0: raise ApiError("Không tìm thấy bình luận hoặc bạn không có quyền xóa.", 404)
    return jsonify(ok=True, message="Đã xóa bình luận.")

@app.get("/api/posts/search")
def search_posts():
    term = (request.args.get("q") or "").strip()
    if len(term) < 2 or len(term) > 80: raise ApiError("Nhập từ 2 đến 80 ký tự để tìm kiếm.")
    matches = run("""MATCH (author:Person)-[:POSTED]->(post:Post)
        WHERE coalesce(post.searchText, '') CONTAINS $term
        RETURN author.id AS author_id, post.postId AS post_id, post.content AS content,
          post.createdAt AS created_at ORDER BY created_at DESC LIMIT 30""", term=fold_name(term))
    names = public_names([row["author_id"] for row in matches])
    for row in matches: row["author_name"] = names[row["author_id"]]
    return jsonify(ok=True, items=matches)

@app.get("/api/profile/<int:person_id>")
def public_profile(person_id):
    profile = person_or_404(person_id)
    profile["name"] = public_name(person_id)
    viewer_id = current_user()["person_id"]
    posts = run("""MATCH (:Person {id: $person_id})-[:POSTED]->(post:Post)
        WITH post ORDER BY post.createdAt DESC LIMIT 30
        OPTIONAL MATCH (liker:Person)-[like:LIKED]->(post)
        WITH post, count(DISTINCT like) AS like_count,
          count(DISTINCT CASE WHEN liker.id = $viewer_id THEN like END) > 0 AS liked
        OPTIONAL MATCH (:Person)-[:WROTE]->(comment:Comment)-[:ON_POST]->(post)
        RETURN post.postId AS post_id, post.content AS content, post.createdAt AS created_at,
          like_count, liked, count(DISTINCT comment) AS comment_count
        ORDER BY created_at DESC""", person_id=person_id, viewer_id=viewer_id)
    return jsonify(ok=True, profile=profile, posts=posts)

@app.get("/api/admin/accounts")
def admin_accounts():
    require_admin()
    rows = run("""MATCH (account:Account {role: 'USER'})-[:HAS_PROFILE]->(person:Person)
        RETURN account.accountId AS account_id, account.username AS username,
          account.role AS role, account.active AS active, person.id AS person_id
        ORDER BY username""")
    names = public_names([row["person_id"] for row in rows])
    for row in rows: row["name"] = names[row["person_id"]]
    return jsonify(ok=True, items=rows)

@app.get("/api/admin/people")
def admin_people():
    require_admin()
    page = max(1, as_int(request.args.get("page", 1), "Trang"))
    size = 30
    term = (request.args.get("q") or "").strip()
    status = request.args.get("status", "all")
    if len(term) > 80 or status not in ("all", "with_account", "without_account", "active", "locked"):
        raise ApiError("Bộ lọc không hợp lệ.")
    filter_query = """MATCH (person:Person)
        OPTIONAL MATCH (account:Account {role: 'USER'})-[:HAS_PROFILE]->(person)
        WITH person, collect(account) AS accounts
        WITH person, head(accounts) AS account
        WHERE ($term = '' OR coalesce(person.searchName, '') CONTAINS $term
               OR coalesce(account.username, '') CONTAINS $term)
          AND ($status = 'all'
               OR ($status = 'with_account' AND account IS NOT NULL)
               OR ($status = 'without_account' AND account IS NULL)
               OR ($status = 'active' AND account.active = true)
               OR ($status = 'locked' AND account.active = false))
        """
    parameters = {"term": fold_name(term), "status": status}
    total = run(filter_query + "RETURN count(person) AS total", **parameters)[0]["total"]
    rows = run(filter_query + """RETURN person.id AS id, person.displayName AS display_name,
          account.accountId AS account_id, account.username AS username, account.active AS active
        ORDER BY id SKIP $offset LIMIT $size""", **parameters,
        offset=(page - 1) * size, size=size)
    names = public_names([row["id"] for row in rows],
                         {row["id"]: row["display_name"] for row in rows})
    for row in rows:
        row["name"] = names[row["id"]]
        row.pop("display_name", None)
    return jsonify(ok=True, items=rows, total=total, page=page, page_size=size)

@app.get("/api/admin/posts")
def admin_posts():
    require_admin()
    page = max(1, as_int(request.args.get("page", 1), "Trang"))
    size = 20
    term = (request.args.get("q") or "").strip()
    source = request.args.get("source", "all")
    if len(term) > 80 or source not in ("all", "DEMO_SEED", "WEB_DEMO"):
        raise ApiError("Bộ lọc không hợp lệ.")
    filter_query = """MATCH (author:Person)-[:POSTED]->(post:Post)
        WHERE ($term = '' OR coalesce(post.searchText, '') CONTAINS $term
               OR coalesce(author.searchName, '') CONTAINS $term)
          AND ($source = 'all' OR post.source = $source)
        """
    parameters = {"term": fold_name(term), "source": source}
    total = run(filter_query + "RETURN count(post) AS total", **parameters)[0]["total"]
    rows = run(filter_query + """RETURN author.id AS author_id, author.displayName AS author_display_name,
          post.postId AS post_id, post.content AS content,
          post.createdAt AS created_at, post.source AS source
        ORDER BY created_at DESC SKIP $offset LIMIT $size""", **parameters,
        offset=(page - 1) * size, size=size)
    names = public_names([row["author_id"] for row in rows],
                         {row["author_id"]: row["author_display_name"] for row in rows})
    for row in rows:
        row["author_name"] = names[row["author_id"]]
        row.pop("author_display_name", None)
    return jsonify(ok=True, items=rows, total=total, page=page, page_size=size)

@app.get("/api/admin/graph")
def admin_graph():
    require_admin()
    person_id = as_int(request.args.get("person_id", 107), "Người dùng")
    summary = {
        "people": run("MATCH (n:Person) RETURN count(n) AS value")[0]["value"],
        "accounts": run("MATCH (n:Account) RETURN count(n) AS value")[0]["value"],
        "posts": run("MATCH (n:Post) RETURN count(n) AS value")[0]["value"],
        "comments": run("MATCH (n:Comment) RETURN count(n) AS value")[0]["value"],
        "notifications": run("MATCH (n:Notification) RETURN count(n) AS value")[0]["value"],
        "friendships": run("MATCH ()-[r:FRIEND]-() RETURN count(DISTINCT r) AS value")[0]["value"],
        "likes": run("MATCH ()-[r:LIKED]->() RETURN count(r) AS value")[0]["value"],
        "pendingRequests": run("MATCH ()-[r:FRIEND_REQUEST {status: 'PENDING'}]->() RETURN count(r) AS value")[0]["value"],
    }
    center_rows = run("""MATCH (person:Person {id: $person_id})
        OPTIONAL MATCH (person)-[:FRIEND]-(friend:Person)
        WITH person, count(DISTINCT friend) AS friend_count
        OPTIONAL MATCH (person)-[:POSTED]->(post:Post)
        WITH person, friend_count, count(DISTINCT post) AS post_count
        OPTIONAL MATCH (person)-[:WROTE]->(comment:Comment)
        WITH person, friend_count, post_count, count(DISTINCT comment) AS comment_count
        OPTIONAL MATCH (account:Account {role: 'USER'})-[:HAS_PROFILE]->(person)
        RETURN person.id AS id, person.displayName AS display_name,
          friend_count, post_count, comment_count,
          account.username AS username, account.active AS account_active""",
        person_id=person_id)
    if not center_rows:
        raise ApiError("Không tìm thấy hồ sơ người dùng trong đồ thị.", 404)
    center = center_rows[0]
    neighbor_rows = run("""MATCH (:Person {id: $person_id})-[:FRIEND]-(friend:Person)
        OPTIONAL MATCH (friend)-[:FRIEND]-(neighbor:Person)
        RETURN friend.id AS id, friend.displayName AS display_name,
          count(DISTINCT neighbor) AS degree
        ORDER BY id LIMIT 12""", person_id=person_id)
    neighbor_ids = [row["id"] for row in neighbor_rows]
    node_ids = [person_id, *neighbor_ids]
    edge_rows = run("""MATCH (source:Person)-[:FRIEND]-(target:Person)
        WHERE source.id IN $ids AND target.id IN $ids AND source.id < target.id
        RETURN source.id AS source, target.id AS target LIMIT 100""", ids=node_ids)
    names = public_names(node_ids, {row["id"]: row["display_name"] for row in [center, *neighbor_rows]})
    nodes = [{"id": person_id, "name": names[person_id], "degree": center["friend_count"], "focus": True}]
    nodes.extend({"id": row["id"], "name": names[row["id"]], "degree": row["degree"], "focus": False}
                 for row in neighbor_rows)
    center.update(name=names[person_id])
    center.pop("display_name", None)
    return jsonify(ok=True, summary=summary, focus=center, nodes=nodes,
                   edges=edge_rows, visibleFriendCount=len(neighbor_rows))

@app.post("/api/admin/accounts")
def admin_create_account():
    require_admin()
    body = request.get_json(silent=True) or {}
    display_name = required_text(body.get("name"), "Họ tên", 80)
    username = str(body.get("username") or "").strip().lower()
    password = str(body.get("password") or "")
    if not username.isascii() or not username.replace("_", "").isalnum() or len(username) < 3:
        raise ApiError("Tên đăng nhập cần ít nhất 3 ký tự chữ, số hoặc dấu gạch dưới.")
    if len(password) < 8: raise ApiError("Mật khẩu cần ít nhất 8 ký tự.")
    if body.get("role", "USER") != "USER": raise ApiError("Chỉ được tạo tài khoản người dùng.")
    def create_user(tx):
        if tx.run("MATCH (account:Account {username: $username}) RETURN account.accountId AS id",
                  username=username).single():
            return None
        person_id = tx.run("MATCH (person:Person) RETURN coalesce(max(person.id), -1) + 1 AS next_id").single()["next_id"]
        return tx.run("""CREATE (person:Person {id: $person_id, displayName: $display_name,
              searchName: $search_name, profileSource: 'WEB_CREATED'})
            CREATE (account:Account {accountId: $account_id, username: $username,
              passwordHash: $password_hash, role: 'USER', active: true})
            CREATE (account)-[:HAS_PROFILE]->(person)
            RETURN account.accountId AS id, person.id AS person_id""",
            person_id=person_id, display_name=display_name, search_name=fold_name(display_name), account_id=str(uuid4()),
            username=username, password_hash=generate_password_hash(password)).single().data()
    # The demo runs as one Flask process; serialize the max(id)+1 allocation there.
    with _ACCOUNT_CREATE_LOCK:
        for attempt in range(3):
            try:
                record = write_transaction(create_user)
                break
            except ConstraintError:
                if attempt == 2:
                    raise ApiError("Không thể cấp mã hồ sơ duy nhất. Vui lòng thử lại.", 409)
    if record is None: raise ApiError("Tên đăng nhập đã tồn tại.", 409)
    return jsonify(ok=True, message="Đã thêm người dùng.", record=record)

@app.patch("/api/admin/accounts/<account_id>")
def admin_update_account(account_id):
    require_admin()
    body = request.get_json(silent=True) or {}
    active = body.get("active")
    if not isinstance(active, bool): raise ApiError("Trạng thái không hợp lệ.")
    rows = run("""MATCH (account:Account {accountId: $account_id, role: 'USER'})
        SET account.active = $active RETURN account.accountId AS id""", account_id=account_id, active=active)
    if not rows: raise ApiError("Không tìm thấy tài khoản.", 404)
    return jsonify(ok=True, message="Đã cập nhật tài khoản.")

@app.post("/api/requests")
def create_request():
    body = request.get_json(silent=True) or {}
    sender_id, receiver_id = as_int(body.get("sender_id"), "ID người gửi"), as_int(body.get("receiver_id"), "ID người nhận")
    actor = require_actor(sender_id)
    if sender_id == receiver_id: raise ApiError("Không thể gửi lời mời cho chính mình.")
    timestamp = datetime.now(timezone.utc).isoformat()
    def save_request(tx):
        rows = tx.run("""MATCH (sender:Person {id: $sender_id}), (receiver:Person {id: $receiver_id})
            OPTIONAL MATCH (sender)-[friendship:FRIEND]-(receiver)
            WITH sender, receiver, friendship WHERE friendship IS NULL
            MERGE (sender)-[friend_request:FRIEND_REQUEST]->(receiver)
            ON CREATE SET friend_request.status = 'PENDING', friend_request.createdAt = $timestamp
            WITH sender, receiver, friend_request, friend_request.status AS previous_status
            FOREACH (_ IN CASE WHEN previous_status = 'CANCELLED' THEN [1] ELSE [] END |
              SET friend_request.status = 'PENDING', friend_request.createdAt = $timestamp,
                  friend_request.respondedAt = null)
            RETURN sender.id AS sender_id, receiver.id AS receiver_id,
              friend_request.status AS status, friend_request.createdAt AS created_at""",
            sender_id=sender_id, receiver_id=receiver_id, timestamp=timestamp).data()
        if not rows:
            return {"error": "Không thể tạo lời mời. Hai người có thể đã là bạn hoặc ID không tồn tại."}
        if rows[0]["status"] != "PENDING":
            return {"error": f"Không thể gửi lại lời mời có trạng thái {rows[0]['status']}."}
        if rows[0]["created_at"] == timestamp:
            create_notification(receiver_id, sender_id, "FRIEND_REQUEST",
                f"{actor['name']} đã gửi lời mời kết bạn.", sender_id, actor["name"],
                f"FRIEND_REQUEST:{sender_id}:{receiver_id}", tx=tx)
        check = tx.run("""MATCH (:Person {id: $sender_id})-[request:FRIEND_REQUEST {status: 'PENDING'}]->(:Person {id: $receiver_id})
            RETURN count(request) AS saved_requests""", sender_id=sender_id,
            receiver_id=receiver_id).single().data()
        return {"record": rows[0], "verification": check}
    result = write_transaction(save_request)
    if "error" in result: raise ApiError(result["error"])
    return jsonify(ok=True, message="Đã gửi lời mời kết bạn.", **result)

@app.post("/api/requests/<int:sender_id>/<int:receiver_id>/accept")
def accept_request(sender_id, receiver_id):
    actor = require_actor(receiver_id)
    timestamp = datetime.now(timezone.utc).isoformat()
    def accept(tx):
        rows = tx.run("""MATCH (sender:Person {id: $sender_id})-[request:FRIEND_REQUEST {status: 'PENDING'}]->(receiver:Person {id: $receiver_id})
            MERGE (sender)-[friendship:FRIEND]->(receiver)
            ON CREATE SET friendship.createdFrom = 'WEB_DEMO', friendship.createdAt = $timestamp
            SET request.status = 'ACCEPTED', request.respondedAt = $timestamp
            RETURN sender.id AS sender_id, receiver.id AS receiver_id,
              request.status AS request_status, friendship.createdFrom AS friendship_source""",
            sender_id=sender_id, receiver_id=receiver_id, timestamp=timestamp).data()
        if not rows:
            return None
        create_notification(sender_id, receiver_id, "FRIEND_ACCEPTED",
            f"{actor['name']} đã chấp nhận lời mời kết bạn của bạn.", receiver_id, actor["name"],
            f"FRIEND_ACCEPTED:{sender_id}:{receiver_id}", tx=tx)
        tx.run("""MATCH (notification:Notification {eventKey: $event_key})
            SET notification.read = true""", event_key=f"FRIEND_REQUEST:{sender_id}:{receiver_id}").consume()
        check = tx.run("""MATCH (:Person {id: $sender_id})-[friendship:FRIEND]-(:Person {id: $receiver_id})
            RETURN count(friendship) AS saved_friendships""", sender_id=sender_id,
            receiver_id=receiver_id).single().data()
        return {"record": rows[0], "verification": check}
    result = write_transaction(accept)
    if result is None: raise ApiError("Không có lời mời đang chờ để chấp nhận.", 404)
    return jsonify(ok=True, message="Đã chấp nhận lời mời kết bạn.", **result)

@app.post("/api/requests/<int:sender_id>/<int:receiver_id>/cancel")
def cancel_request(sender_id, receiver_id):
    require_actor(sender_id)
    def cancel(tx):
        check = tx.run("""MATCH (:Person {id: $sender_id})-[request:FRIEND_REQUEST {status: 'PENDING'}]->(:Person {id: $receiver_id})
            SET request.status = 'CANCELLED', request.respondedAt = $timestamp
            RETURN count(request) AS updated_requests""", sender_id=sender_id,
            receiver_id=receiver_id, timestamp=datetime.now(timezone.utc).isoformat()).single().data()
        if check["updated_requests"]:
            tx.run("""MATCH (notification:Notification {eventKey: $event_key})
                DETACH DELETE notification""", event_key=f"FRIEND_REQUEST:{sender_id}:{receiver_id}").consume()
        return check
    check = write_transaction(cancel)
    if check["updated_requests"] == 0: raise ApiError("Không có lời mời đang chờ để hủy.", 404)
    return jsonify(ok=True, message="Đã hủy lời mời kết bạn.", verification=check)

@app.post("/api/friends/<int:friend_id>/remove")
def remove_friend(friend_id):
    body = request.get_json(silent=True) or {}
    person_id = as_int(body.get("person_id"), "ID người dùng")
    require_actor(person_id)
    if person_id == friend_id: raise ApiError("Không thể hủy kết bạn với chính mình.")
    removed = run("""MATCH (:Person {id: $person_id})-[friendship:FRIEND]-(:Person {id: $friend_id})
        DELETE friendship RETURN count(*) AS removed""", person_id=person_id, friend_id=friend_id)[0]["removed"]
    if removed == 0: raise ApiError("Hai người hiện không có quan hệ bạn bè.", 404)
    remaining = run("""MATCH (:Person {id: $person_id})-[friendship:FRIEND]-(:Person {id: $friend_id})
        RETURN count(friendship) AS friendships""", person_id=person_id, friend_id=friend_id)[0]
    return jsonify(ok=True, message="Đã hủy kết bạn.", verification=remaining)

if __name__ == "__main__":
    if "--init-demo-accounts" in sys.argv:
        seed_account("demo", os.getenv("DEMO_USER_PASSWORD", "Demo12345!"), "USER", 107)
        seed_account("demo2", os.getenv("DEMO_USER2_PASSWORD", "Demo212345!"), "USER", 513)
        seed_account("admin", os.getenv("DEMO_ADMIN_PASSWORD", "12345678"), "ADMIN", 400)
        run("""MATCH (account:Account {role: 'ADMIN'})
            WHERE account.username <> 'admin' SET account.role = 'USER'""")
        created = seed_remaining_people()
        renamed = normalize_generated_usernames()
        password_hash = generate_password_hash(os.getenv("IMPORTED_USER_PASSWORD", "12345678"))
        updated_passwords = run("""MATCH (account:Account {role: 'USER', generated: true})
            SET account.passwordHash = $password_hash
            RETURN count(account) AS updated""", password_hash=password_hash)[0]["updated"]
        indexed_people, indexed_posts = sync_search_metadata()
        print(f"Account sync complete; created {created}, renamed {renamed}, reset {updated_passwords} generated passwords; refreshed search fields for {indexed_people} people and {indexed_posts} posts.")
    elif "--sync-search-metadata" in sys.argv:
        indexed_people, indexed_posts = sync_search_metadata()
        print(f"Search metadata updated for {indexed_people} people and {indexed_posts} posts.")
    else:
        app.run(host="127.0.0.1", port=int(os.getenv("FLASK_PORT", "5000")), debug=True)

