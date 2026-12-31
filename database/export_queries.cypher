// Run each query in Memgraph Lab and use Download -> CSV to export its result.
// These are data extracts for interchange/analysis, not a complete graph backup.

// People and demo profile fields.
MATCH (person:Person)
RETURN person.id AS id,
       person.displayName AS displayName,
       person.avatar AS avatar,
       person.profileSource AS profileSource
ORDER BY id;

// SNAP friendship edges (stored once, but semantically undirected).
MATCH (source:Person)-[friendship:FRIEND {source: "SNAP"}]->(target:Person)
RETURN source.id AS source, target.id AS target
ORDER BY source, target;

// Posts and authors.
MATCH (author:Person)-[:POSTED]->(post:Post)
RETURN post.postId AS postId, author.id AS authorId,
       post.content AS content, post.createdAt AS createdAt,
       post.updatedAt AS updatedAt, post.source AS source
ORDER BY createdAt;

// Comments and their links to author/post.
MATCH (author:Person)-[:WROTE]->(comment:Comment)-[:ON_POST]->(post:Post)
RETURN comment.commentId AS commentId, author.id AS authorId,
       post.postId AS postId, comment.content AS content,
       comment.createdAt AS createdAt, comment.updatedAt AS updatedAt
ORDER BY createdAt;

// Likes as an edge list.
MATCH (person:Person)-[like:LIKED]->(post:Post)
RETURN person.id AS personId, post.postId AS postId, like.createdAt AS createdAt
ORDER BY createdAt;
