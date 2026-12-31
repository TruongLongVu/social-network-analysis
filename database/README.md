# Memgraph database for the social-network demo

This database combines the SNAP Facebook friendship graph with sample posts. The running web demo creates additional accounts, posts, likes, comments, friend requests, friendships, and notifications in Memgraph, then reads them back for the interface.

## Graph schema

Memgraph stores a property graph rather than relational tables. The following table-like summary shows the labels and relationship types used by the demo.

### Node labels

| Label | Properties | Purpose |
|---|---|---|
| `Person` | `id` integer; `displayName` string; `avatar` string; `profileSource` string | An anonymized SNAP user. `id` remains the internal key. Display name and avatar key are stable demo values, not real Facebook profile data. |
| `Post` | `postId` string; `content` string; `createdAt` ISO-8601 UTC string; `source` string | A sample or web-created post. |
| `Comment` | `commentId` string; `content` string; `createdAt` ISO-8601 UTC string | A comment created from the web demo. |
| `Notification` | `notificationId`, `eventKey`, `type`, `message`, `actorId`, `actorName`, `targetId`, `createdAt`, `read` | A persisted event shown in the recipient's notification menu. |
| `Account` | `accountId`, `username`, `passwordHash`, `role`, `active` | Login account. `USER` accounts link to a `Person`; the sole `ADMIN` account is separate from social profiles. |

### Relationship types

| Type | Properties | Pattern | Purpose |
|---|---|---|---|
| `FRIEND` | `source` = `SNAP` for imported edges; web-created edges may use `source` = `WEB_DEMO` and `createdAt` | `(Person)-[:FRIEND]-(Person)` | Friendship graph. SNAP edges are stored once with an arbitrary direction and queried undirected. |
| `POSTED` | None | `(Person)-[:POSTED]->(Post)` | Identifies the author of a post. |
| `LIKED` | `createdAt` ISO-8601 UTC string | `(Person)-[:LIKED]->(Post)` | Records one person's like of a post. The app uses `MERGE`, so repeated like requests do not create duplicate likes. The demo does not provide unlike. |
| `WROTE` | None | `(Person)-[:WROTE]->(Comment)` | Identifies the comment author. |
| `ON_POST` | None | `(Comment)-[:ON_POST]->(Post)` | Associates a comment with its post. |
| `FRIEND_REQUEST` | `status`, `createdAt`, `respondedAt` | `(Person)-[:FRIEND_REQUEST]->(Person)` | Optional friend-request workflow: `PENDING`, `ACCEPTED`, or `CANCELLED`. Accepting creates a `FRIEND` relationship. |
| `HAS_PROFILE` | None | `(Account {role: 'USER'})-[:HAS_PROFILE]->(Person)` | Connects a user login to its social profile. |
| `FOR` | None | `(Notification)-[:FOR]->(Person)` | Associates a notification with its recipient. |

Graph overview:

```text
(Person)-[:FRIEND]-(Person)
(Person)-[:POSTED]->(Post)
(Person)-[:LIKED]->(Post)
(Person)-[:WROTE]->(Comment)-[:ON_POST]->(Post)
(Person)-[:FRIEND_REQUEST {status}]->(Person)
(Account)-[:HAS_PROFILE]->(Person)
(Notification)-[:FOR]->(Person)
```

## What is already in the project

The project already contains the SNAP source edge list and prepared CSV files:

- `facebook_combined.txt`: source edge list.
- `facebook_nodes.csv`: `id` header and unique person IDs.
- `facebook_edges.csv`: `source,target` header and undirected edges, each included once.
- `prepare_data.ps1`: regenerates the CSV files and checks malformed rows, self-loops, and duplicate undirected edges.
- `indexes.cypher`: one-time label-property indexes and uniqueness constraints for identifiers used during imports and app writes.
- `export_queries.cypher`: graph extracts that can be downloaded as CSV from Memgraph Lab.

The source graph contains 4,039 people and 88,234 undirected friendships. It has no real names, avatars, posts, likes, or comments. The import script gives each person a stable placeholder display name and avatar key, and creates three fixed seed posts so a first-time feed is not empty. These are demo values only. Run `app.py --init-demo-accounts` after import to create one login `Account` for every `Person`, plus one separate Admin account.

Posts submitted through the web, likes, comments, requests, friendships, accounts, and notifications are created by the application. `demo_schema.cypher` contains inspection and validation queries for Memgraph Lab; it does not create or delete graph data.

## Start Memgraph Platform

Start Docker Desktop first. If the container already exists:

```powershell
docker start memgraph-platform
```

For a new container, run this once from PowerShell:

```powershell
docker run -d --name memgraph-platform -p 7687:7687 -p 7444:7444 -p 3000:3000 memgraph/memgraph-platform
```

Open `http://localhost:3000` and choose **Connect now**. Memgraph Lab connects to the Bolt endpoint at `127.0.0.1:7687`.

## Load the complete demo database

This procedure clears the graph currently selected in Memgraph Lab, then reloads SNAP and the sample posts. It is destructive. Only run the clear step if you are intentionally replacing the old graph. If you need the current data, export a backup first.

1. In Memgraph Lab, open **Query** and confirm the active connection points to the intended local Memgraph instance.
2. To replace the old graph, run:

   ```cypher
   MATCH (n)
   DETACH DELETE n;
   ```

3. At the project root in PowerShell, copy the prepared CSV files into the running container:

   ```powershell
   docker cp .\database\facebook_nodes.csv memgraph-platform:/usr/lib/memgraph/facebook_nodes.csv
   docker cp .\database\facebook_edges.csv memgraph-platform:/usr/lib/memgraph/facebook_edges.csv
   ```

4. In Memgraph Lab **Query**, run the statements in `import_data.cypher` in order. The first two statements load people and friendships; the remaining statements assign stable placeholder profile data and create three sample posts. Alternatively, run the whole file from PowerShell at the project root:

   ```powershell
   Get-Content -Raw .\database\import_data.cypher | docker exec -i memgraph-platform mgconsole --no_history
   ```

For a fresh import, run `indexes.cypher` once before loading the relationship CSV. It indexes `Person.id` so each imported edge can find its endpoint without scanning every person, and adds uniqueness guards for application IDs such as usernames, post IDs, and notification IDs. If indexes or constraints already exist, do not rerun their creation statements; inspect with `SHOW INDEX INFO;` and `SHOW CONSTRAINT INFO;`. The group should check for duplicate values before adding a missing constraint to an existing graph.

5. Run the inspection queries from `demo_schema.cypher` in Lab. Expected initial counts:

   | Query | Expected result |
   |---|---:|
   | `Person` nodes | 4,039 |
   | `FRIEND` relationships with `source = 'SNAP'` | 88,234 |
   | `Post` nodes with `source = 'DEMO_SEED'` | 3 |
   | `Comment` nodes | 0 |
   | `LIKED` relationships | 0 |

The import uses `MERGE` for people, SNAP edges, and seed posts, so rerunning it does not create duplicate copies when the graph is in the expected initial state. It does not delete web-generated content. Use the clean-and-reload procedure when you need a fresh demo run.

## Verify demo writes in Memgraph Lab

After the web app creates posts, likes, or comments, run these read-only checks in Lab:

```cypher
MATCH (author:Person)-[:POSTED]->(post:Post)
RETURN author.id, author.displayName, post.postId, post.content, post.createdAt
ORDER BY post.createdAt DESC;
```

```cypher
MATCH (person:Person)-[like:LIKED]->(post:Post)
RETURN person.id, post.postId, like.createdAt
ORDER BY like.createdAt DESC;
```

```cypher
MATCH (person:Person)-[:WROTE]->(comment:Comment)-[:ON_POST]->(post:Post)
RETURN person.id, comment.commentId, comment.content, comment.createdAt, post.postId
ORDER BY comment.createdAt DESC;
```

```cypher
MATCH (notification:Notification)-[:FOR]->(recipient:Person)
RETURN notification.type, notification.message, notification.read,
       notification.createdAt, recipient.id AS recipientId
ORDER BY notification.createdAt DESC LIMIT 50;
```

Reloading the feed reads the graph and displays saved content. A repeated like by the same person should leave the number of `LIKED` relationships unchanged; the app uses `MERGE` and returns the saved state.

## Friend recommendations

The SNAP friendship graph can still support degree and common-friend recommendations. Existing queries are in `queries.cypher`. Friend edges are undirected semantically, although each SNAP pair is stored once with an arbitrary direction.

## Export, backup, and restore

### Export query results as CSV

In Memgraph Lab, run each statement in `export_queries.cypher` separately. Use the result panel's **Download** action and choose CSV. The exports are data extracts for analysis or transfer; they are not a complete graph backup because account hashes, notifications, and all relationship details are not included in every extract.

### Full graph backup and restore through Memgraph Lab

1. In Lab, confirm the active connection and open **Import & Export**.
2. Export the current database to a CYPHERL file and save it outside the container. Keep this file private because it may contain account records and password hashes.
3. To restore, connect Lab to the intended Memgraph instance and use **Import & Export** to import the CYPHERL file.
4. Restore into an empty graph when replacing a full backup. Importing a graph export into a graph that already contains the same data can create duplicate nodes/relationships depending on the generated statements.
5. Run the count and consistency queries in `demo_schema.cypher` and verify that the expected node/relationship counts are present.

This Lab export/import is a logical graph backup. It is separate from copying Memgraph's on-disk data directory or snapshot files. The group must actually export, import into a clean test graph, and record the before/after results before reporting backup/restore as verified. The clear command in the loading section deletes all graph data and should only be used when intentionally resetting the demo.

## Notes

- The names and avatar keys are generated placeholders; do not present them as real SNAP or Facebook profile data.
- `postId` and `commentId` are application-generated string identifiers, independent of SNAP integer IDs.
- Store timestamps as ISO-8601 UTC values for consistent ordering.
- The web app creates `Notification` nodes only when a user receives a friend request, gets a request accepted, or receives a new like/comment on their post. Each notification links to its recipient with `FOR`; notification reads are tracked by the `read` property.
- A clean reload deletes every node and relationship in the selected graph. Export a backup before doing so if there is data to preserve.
- `indexes.cypher` is a one-time setup file; repeated index or constraint creation may fail if it already exists.
