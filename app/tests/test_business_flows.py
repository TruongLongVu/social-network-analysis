"""Small command-line integration tests for Circle's Memgraph workflows.

Run against the local demo database with RUN_MEMGRAPH_INTEGRATION=1 and
TEST_ADMIN_PASSWORD set. Each test creates two temporary users and removes
their graph data afterward; it never resets the database.
"""

import os
import unittest
from uuid import uuid4

import app as circle


class MemgraphWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.getenv("RUN_MEMGRAPH_INTEGRATION") != "1":
            raise unittest.SkipTest("Set RUN_MEMGRAPH_INTEGRATION=1 to use the connected demo database.")

        cls.admin_username = os.getenv("TEST_ADMIN_USERNAME", "admin")
        cls.admin_password = os.getenv("TEST_ADMIN_PASSWORD")
        if not cls.admin_password:
            raise unittest.SkipTest("Set TEST_ADMIN_PASSWORD to the local demo administrator password.")

        circle.app.config.update(TESTING=True)
        try:
            circle.graph_driver().verify_connectivity()
        except Exception as error:
            uri = os.getenv("MEMGRAPH_URI", "bolt://127.0.0.1:7687")
            raise unittest.SkipTest(f"Memgraph is unavailable at {uri}: {error}")

        cls.admin_client = circle.app.test_client()
        admin_login = cls.admin_client.post("/api/auth/login", json={
            "username": cls.admin_username,
            "password": cls.admin_password,
        })
        if admin_login.status_code != 200:
            raise unittest.SkipTest(
                "Admin login failed; set TEST_ADMIN_PASSWORD to the actual current password, "
                "not the documentation placeholder."
            )

    def setUp(self):
        self.token = uuid4().hex[:10]
        self.password = "CodexFlow!2026"
        self.usernames = [f"codex_flow_{self.token}_{suffix}" for suffix in ("a", "b")]
        self.person_ids = []
        self.admin = self.admin_client
        self.addCleanup(self.cleanup_fixtures)

        for suffix, username in zip(("A", "B"), self.usernames):
            response = self.admin.post("/api/admin/accounts", json={
                "name": f"Codex Flow {suffix} {self.token}",
                "username": username,
                "password": self.password,
            })
            self.assertEqual(response.status_code, 200, response.get_json())
            self.person_ids.append(response.get_json()["record"]["person_id"])

        self.user_a = self.login(self.usernames[0], self.password)
        self.user_b = self.login(self.usernames[1], self.password)
        self.person_a, self.person_b = self.person_ids

    @staticmethod
    def login(username, password):
        client = circle.app.test_client()
        response = client.post("/api/auth/login", json={"username": username, "password": password})
        if response.status_code != 200:
            raise AssertionError(f"Login failed for {username}: {response.get_json()}")
        return client

    def cleanup_fixtures(self):
        if not getattr(self, "usernames", None):
            return
        try:
            rows = circle.run("""MATCH (account:Account)-[:HAS_PROFILE]->(person:Person)
                WHERE account.username IN $usernames RETURN collect(person.id) AS ids""",
                usernames=self.usernames)
            ids = rows[0]["ids"] if rows else []
            if ids:
                circle.run("""MATCH (notification:Notification)
                    WHERE notification.actorId IN $ids OR notification.targetId IN $targets
                    DETACH DELETE notification""",
                    ids=ids, targets=[str(person_id) for person_id in ids])
                circle.run("""MATCH (writer:Person)-[:WROTE]->(comment:Comment)
                    WHERE writer.id IN $ids DETACH DELETE comment""", ids=ids)
                circle.run("""MATCH (author:Person)-[:POSTED]->(post:Post)
                    WHERE author.id IN $ids DETACH DELETE post""", ids=ids)
            circle.run("""MATCH (account:Account)
                WHERE account.username IN $usernames
                OPTIONAL MATCH (account)-[:HAS_PROFILE]->(person:Person)
                DETACH DELETE account, person""", usernames=self.usernames)
        except Exception as error:
            print(f"Integration fixture cleanup needs attention: {error}")

    def create_post(self, author=None, content=None):
        author = self.person_a if author is None else author
        content = content or f"CodexFlow{self.token} post"
        response = self.user_a.post("/api/posts", json={"author_id": author, "content": content})
        self.assertEqual(response.status_code, 200, response.get_json())
        return response.get_json()["post_id"]

    def account_id(self, username):
        rows = circle.run("""MATCH (account:Account {username: $username})
            RETURN account.accountId AS id""", username=username)
        self.assertEqual(len(rows), 1)
        return rows[0]["id"]

    def test_login_creates_a_reusable_authenticated_session(self):
        response = self.user_a.get("/api/auth/me")
        self.assertEqual(response.status_code, 200, response.get_json())

    def test_admin_account_creation_rejects_duplicate_username(self):
        response = self.admin.post("/api/admin/accounts", json={
            "name": f"Duplicate {self.token}",
            "username": self.usernames[0],
            "password": self.password,
        })
        self.assertEqual(response.status_code, 409, response.get_json())

    def test_user_search_finds_another_profile(self):
        response = self.user_a.get(f"/api/people/search?q={self.token}")
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertTrue(any(item["id"] == self.person_b for item in response.get_json()["items"]))

    def test_user_can_create_edit_search_and_delete_a_post(self):
        post_id = self.create_post(content=f"CodexFlow{self.token} original")

        feed = self.user_a.get("/api/feed")
        self.assertEqual(feed.status_code, 200, feed.get_json())
        self.assertTrue(any(item["post_id"] == post_id for item in feed.get_json()["items"]))

        edited = self.user_a.put(f"/api/posts/{post_id}", json={"content": f"CodexFlow{self.token} edited"})
        self.assertEqual(edited.status_code, 200, edited.get_json())
        search = self.user_a.get(f"/api/posts/search?q=CodexFlow{self.token}")
        self.assertEqual(search.status_code, 200, search.get_json())
        self.assertTrue(any(item["post_id"] == post_id for item in search.get_json()["items"]))

        deleted = self.user_a.delete(f"/api/posts/{post_id}")
        self.assertEqual(deleted.status_code, 200, deleted.get_json())
        remaining = circle.run("MATCH (post:Post {postId: $id}) RETURN count(post) AS total", id=post_id)
        self.assertEqual(remaining[0]["total"], 0)

    def test_like_is_idempotent_and_persisted_as_one_relationship(self):
        post_id = self.create_post()
        for _ in range(2):
            response = self.user_b.post(f"/api/posts/{post_id}/like", json={"person_id": self.person_b})
            self.assertEqual(response.status_code, 200, response.get_json())
            self.assertEqual(response.get_json()["verification"]["saved_likes"], 1)

        rows = circle.run("""MATCH (:Person {id: $person_id})-[like:LIKED]->(:Post {postId: $post_id})
            RETURN count(like) AS total""", person_id=self.person_b, post_id=post_id)
        self.assertEqual(rows[0]["total"], 1)

    def test_comment_can_be_created_read_edited_and_deleted(self):
        post_id = self.create_post()
        content = f"CodexFlow{self.token} comment"
        created = self.user_b.post(f"/api/posts/{post_id}/comments", json={
            "author_id": self.person_b,
            "content": content,
        })
        self.assertEqual(created.status_code, 200, created.get_json())

        comments = self.user_a.get(f"/api/posts/{post_id}/comments")
        self.assertEqual(comments.status_code, 200, comments.get_json())
        comment = next(item for item in comments.get_json()["items"] if item["content"] == content)
        comment_id = comment["comment_id"]

        edited = self.user_b.put(f"/api/comments/{comment_id}", json={"content": f"{content} edited"})
        self.assertEqual(edited.status_code, 200, edited.get_json())
        deleted = self.user_b.delete(f"/api/comments/{comment_id}")
        self.assertEqual(deleted.status_code, 200, deleted.get_json())

    def test_canceled_friend_request_can_be_sent_again_without_friend_edge(self):
        request = self.user_a.post("/api/requests", json={
            "sender_id": self.person_a,
            "receiver_id": self.person_b,
        })
        self.assertEqual(request.status_code, 200, request.get_json())

        first_state = circle.run("""MATCH (:Person {id: $a})-[request:FRIEND_REQUEST {status: 'PENDING'}]
            ->(:Person {id: $b}) RETURN count(request) AS pending""", a=self.person_a, b=self.person_b)
        self.assertEqual(first_state[0]["pending"], 1)
        notifications = self.user_b.get("/api/notifications")
        self.assertEqual(notifications.status_code, 200, notifications.get_json())
        self.assertTrue(any(item["type"] == "FRIEND_REQUEST" for item in notifications.get_json()["items"]))
        no_friend_yet = circle.run("""MATCH (:Person {id: $a})-[friend:FRIEND]-(:Person {id: $b})
            RETURN count(friend) AS total""", a=self.person_a, b=self.person_b)
        self.assertEqual(no_friend_yet[0]["total"], 0)

        for _ in range(2):
            canceled = self.user_a.post(f"/api/requests/{self.person_a}/{self.person_b}/cancel")
            self.assertEqual(canceled.status_code, 200, canceled.get_json())
            if _ == 0:
                resent = self.user_a.post("/api/requests", json={
                    "sender_id": self.person_a,
                    "receiver_id": self.person_b,
                })
                self.assertEqual(resent.status_code, 200, resent.get_json())

        final_state = circle.run("""MATCH (:Person {id: $a})-[request:FRIEND_REQUEST {status: 'PENDING'}]
            ->(:Person {id: $b}) RETURN count(request) AS pending""", a=self.person_a, b=self.person_b)
        self.assertEqual(final_state[0]["pending"], 0)
        after_cancel = self.user_b.get("/api/notifications").get_json()["items"]
        self.assertFalse(any(item["type"] == "FRIEND_REQUEST" for item in after_cancel))

    def test_acceptance_creates_friend_edge_and_unfriend_removes_it(self):
        request = self.user_b.post("/api/requests", json={
            "sender_id": self.person_b,
            "receiver_id": self.person_a,
        })
        self.assertEqual(request.status_code, 200, request.get_json())

        accepted = self.user_a.post(f"/api/requests/{self.person_b}/{self.person_a}/accept")
        self.assertEqual(accepted.status_code, 200, accepted.get_json())
        saved = circle.run("""MATCH (:Person {id: $a})-[friend:FRIEND]-(:Person {id: $b})
            RETURN count(friend) AS total""", a=self.person_a, b=self.person_b)
        self.assertEqual(saved[0]["total"], 1)
        accepted_notifications = self.user_b.get("/api/notifications")
        self.assertTrue(any(item["type"] == "FRIEND_ACCEPTED"
                            for item in accepted_notifications.get_json()["items"]))

        removed = self.user_a.post(f"/api/friends/{self.person_b}/remove", json={"person_id": self.person_a})
        self.assertEqual(removed.status_code, 200, removed.get_json())
        remaining = circle.run("""MATCH (:Person {id: $a})-[friend:FRIEND]-(:Person {id: $b})
            RETURN count(friend) AS total""", a=self.person_a, b=self.person_b)
        self.assertEqual(remaining[0]["total"], 0)

    def test_notification_created_by_like_can_be_marked_read(self):
        post_id = self.create_post()
        liked = self.user_b.post(f"/api/posts/{post_id}/like", json={"person_id": self.person_b})
        self.assertEqual(liked.status_code, 200, liked.get_json())

        response = self.user_a.get("/api/notifications")
        self.assertEqual(response.status_code, 200, response.get_json())
        notification = next(item for item in response.get_json()["items"] if item["type"] == "POST_LIKE")
        read = self.user_a.post(f"/api/notifications/{notification['id']}/read")
        self.assertEqual(read.status_code, 200, read.get_json())

    def test_admin_can_delete_a_user_post(self):
        post_id = self.create_post()
        deleted = self.admin.delete(f"/api/posts/{post_id}")
        self.assertEqual(deleted.status_code, 200, deleted.get_json())
        rows = circle.run("MATCH (post:Post {postId: $id}) RETURN count(post) AS total", id=post_id)
        self.assertEqual(rows[0]["total"], 0)

    def test_admin_can_lock_and_unlock_a_user_account(self):
        account_id = self.account_id(self.usernames[1])
        locked = self.admin.patch(f"/api/admin/accounts/{account_id}", json={"active": False})
        self.assertEqual(locked.status_code, 200, locked.get_json())

        login = circle.app.test_client().post("/api/auth/login", json={
            "username": self.usernames[1],
            "password": self.password,
        })
        self.assertEqual(login.status_code, 401)

        unlocked = self.admin.patch(f"/api/admin/accounts/{account_id}", json={"active": True})
        self.assertEqual(unlocked.status_code, 200, unlocked.get_json())
        restored = self.login(self.usernames[1], self.password)
        self.assertEqual(restored.get("/api/auth/me").status_code, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
