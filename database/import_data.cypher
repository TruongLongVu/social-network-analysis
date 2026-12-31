// 1. Import SNAP people. The CSV has an "id" header.
LOAD CSV FROM "/usr/lib/memgraph/facebook_nodes.csv" WITH HEADER AS row
MERGE (person:Person {id: toInteger(row.id)})
ON CREATE SET
  person.displayName = "Người dùng " + toString(toInteger(row.id)),
  person.avatar = "avatar-" + toString(toInteger(row.id)) + ".png",
  person.profileSource = "DEMO_GENERATED";

// 2. Import the SNAP undirected edges once, with a stored orientation.
// Queries must match FRIEND without an arrow to traverse both directions.
LOAD CSV FROM "/usr/lib/memgraph/facebook_edges.csv" WITH HEADER AS row
MATCH (source:Person {id: toInteger(row.source)})
MATCH (target:Person {id: toInteger(row.target)})
MERGE (source)-[:FRIEND {source: "SNAP"}]->(target);

// 3. Add a few stable sample posts so the demo feed is not empty.
// The timestamps are fixed demo values; posts created by the web use current UTC.
MATCH (person:Person {id: 107})
MERGE (post:Post {postId: "seed-post-107-001"})
ON CREATE SET
  post.content = "Bắt đầu một ngày mới với nhiều năng lượng!",
  post.createdAt = "2026-01-10T08:00:00Z",
  post.source = "DEMO_SEED"
MERGE (person)-[:POSTED]->(post);

MATCH (person:Person {id: 513})
MERGE (post:Post {postId: "seed-post-513-001"})
ON CREATE SET
  post.content = "Cuối tuần là dịp tuyệt vời để khám phá điều mới.",
  post.createdAt = "2026-01-11T09:30:00Z",
  post.source = "DEMO_SEED"
MERGE (person)-[:POSTED]->(post);

MATCH (person:Person {id: 400})
MERGE (post:Post {postId: "seed-post-400-001"})
ON CREATE SET
  post.content = "Hôm nay mình vừa hoàn thành một mục tiêu nhỏ.",
  post.createdAt = "2026-01-12T14:15:00Z",
  post.source = "DEMO_SEED"
MERGE (person)-[:POSTED]->(post);
