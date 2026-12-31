// Run once on a fresh database before importing relationships.
// Check existing indexes first with: SHOW INDEX INFO;
// These label-property indexes accelerate MERGE/MATCH by stable identifiers.
CREATE INDEX ON :Person(id);
CREATE INDEX ON :Account(username);
CREATE INDEX ON :Account(accountId);
CREATE INDEX ON :Post(postId);
CREATE INDEX ON :Comment(commentId);
CREATE INDEX ON :Notification(eventKey);
CREATE INDEX ON :Notification(notificationId);

// One-time uniqueness guards for identifiers used by application writes.
CREATE CONSTRAINT ON (person:Person) ASSERT person.id IS UNIQUE;
CREATE CONSTRAINT ON (account:Account) ASSERT account.username IS UNIQUE;
CREATE CONSTRAINT ON (account:Account) ASSERT account.accountId IS UNIQUE;
CREATE CONSTRAINT ON (post:Post) ASSERT post.postId IS UNIQUE;
CREATE CONSTRAINT ON (comment:Comment) ASSERT comment.commentId IS UNIQUE;
CREATE CONSTRAINT ON (notification:Notification) ASSERT notification.eventKey IS UNIQUE;
CREATE CONSTRAINT ON (notification:Notification) ASSERT notification.notificationId IS UNIQUE;

// Verify the indexes created above.
SHOW INDEX INFO;
SHOW CONSTRAINT INFO;
