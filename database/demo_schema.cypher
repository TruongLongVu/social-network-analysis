// Complete application graph model, including labels, relationship types,
// directions, counts, and property counts. In Memgraph Lab, select Graph results.
CALL meta_util.schema(true)
YIELD nodes, relationships
RETURN nodes, relationships;

// Alternative: inspect schema in a table if meta_util is not available.
SHOW SCHEMA INFO;

// Count every demo entity type.
MATCH (person:Person)
RETURN count(person) AS people;

MATCH (post:Post)
RETURN count(post) AS posts;

MATCH (comment:Comment)
RETURN count(comment) AS comments;

MATCH (account:Account)-[:HAS_PROFILE]->(person:Person)
RETURN account.username AS username, account.role AS role,
       account.active AS active, person.id AS personId
ORDER BY username;

// Count SNAP friendships once per stored relationship.
MATCH ()-[friendship:FRIEND {source: "SNAP"}]-()
RETURN count(DISTINCT friendship) AS snapFriendships;

// Read the feed, with author and reaction/comment totals.
MATCH (author:Person)-[:POSTED]->(post:Post)
OPTIONAL MATCH (liker:Person)-[like:LIKED]->(post)
WITH author, post, count(DISTINCT like) AS likeCount
OPTIONAL MATCH (commenter:Person)-[:WROTE]->(comment:Comment)-[:ON_POST]->(post)
RETURN post.postId AS postId,
       post.content AS content,
       post.createdAt AS createdAt,
       author.displayName AS author,
       likeCount,
       count(DISTINCT comment) AS commentCount
ORDER BY post.createdAt DESC
LIMIT 20;

// Verify one person has one like per post (expected: no rows).
MATCH (person:Person)-[like:LIKED]->(post:Post)
WITH person, post, count(like) AS likes
WHERE likes > 1
RETURN person.id AS personId, post.postId AS postId, likes;

// Inspect the graph shape used by a post and its comments.
MATCH path = (author:Person)-[:POSTED]->(:Post)<-[:ON_POST]-(:Comment)<-[:WROTE]-(commenter:Person)
RETURN path
LIMIT 50;

// Inspect graph objects written by the web demo.
MATCH (person:Person)-[like:LIKED]->(post:Post)
RETURN person.id AS personId,
       post.postId AS postId,
       like.createdAt AS likedAt
ORDER BY likedAt DESC
LIMIT 50;

MATCH (person:Person)-[:WROTE]->(comment:Comment)-[:ON_POST]->(post:Post)
RETURN person.id AS personId,
       comment.commentId AS commentId,
       comment.content AS content,
       comment.createdAt AS createdAt,
       post.postId AS postId
ORDER BY createdAt DESC
LIMIT 50;

// This import script is idempotent for Person, FRIEND, and seed posts.
// Web-generated posts, likes, and comments are separate and remain until explicitly cleaned.
