# Chạy ứng dụng Circle

Circle là web demo mạng xã hội trên Memgraph. Dataset có 4.039 người dùng `Person` và 88.234 quan hệ bạn bè `FRIEND`. Mỗi `Person` được gắn một tài khoản đăng nhập `Account`; tài khoản Admin đứng riêng và không có bạn bè hoặc trang cá nhân.

## Chuẩn bị và chạy

Nạp dữ liệu theo `database/README.md`, khởi động Memgraph, sau đó chạy tại thư mục `app`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py --init-demo-accounts
.\.venv\Scripts\python.exe app.py
```

Nếu chưa có `.venv`, tạo bằng `py -m venv .venv`. Lệnh `--init-demo-accounts` có thể chạy lại: nó giữ các tài khoản đã tồn tại, tạo tài khoản cho `Person` chưa có đăng nhập và giữ một Admin duy nhất. Mở `http://127.0.0.1:5000`.

Sau khi cập nhật code trên một database đã có dữ liệu, chạy một lần `.\.venv\Scripts\python.exe app.py --sync-search-metadata` để tạo/cập nhật thuộc tính tìm kiếm chuẩn hóa cho Person và Post. Lệnh này không đổi tài khoản hoặc mật khẩu.

| Tên đăng nhập | Mật khẩu mặc định | Vai trò |
| --- | --- | --- |
| `admin` | `12345678` | Quản trị viên |
| `demo` | `Demo12345!` | Người dùng |
| `demo2` | `Demo212345!` | Người dùng |
| Các tên liền không dấu trong danh sách Admin | `12345678` | Người dùng |

Mật khẩu chỉ dùng cho môi trường demo cục bộ; DB lưu mã băm, không lưu mật khẩu gốc. Có thể đặt `DEMO_ADMIN_PASSWORD`, `DEMO_USER_PASSWORD`, `DEMO_USER2_PASSWORD`, `IMPORTED_USER_PASSWORD` trước khi khởi tạo. Khi chạy lại lệnh đồng bộ, mật khẩu `admin`, `demo`, `demo2` giữ nguyên; mật khẩu mặc định của tài khoản tự sinh được đặt lại theo `IMPORTED_USER_PASSWORD`. Phiên đăng nhập được giữ 14 ngày và khóa phiên cục bộ được lưu trong `app/instance/secret_key`, nên đăng nhập vẫn còn sau F5 hoặc khi Flask tự khởi động lại. Có thể đặt `FLASK_SECRET_KEY` để dùng khóa riêng.

Tên hiển thị của 4.039 hồ sơ dataset được tạo từ tổ hợp họ, tên đệm và tên; quy tắc hiện tại cho 4.039 tên khác nhau. Tên đăng nhập tự sinh là tên hiển thị bỏ dấu và viết liền, ví dụ `nguyenminhan`. Nếu có trùng, hệ thống thêm số ở cuối. Trang Admin hiển thị tên đăng nhập chính xác. `admin`, `demo` và `demo2` giữ nguyên tên đăng nhập.

## Chức năng

Người dùng có thể xem bảng tin, đăng/sửa/xóa bài của mình, định dạng nội dung bằng trình soạn thảo rich text, tải ảnh lên, thích một chiều, bình luận, tìm người và bài viết, xem trang cá nhân, gửi và xử lý lời mời kết bạn, hủy kết bạn, và nhận thông báo về lời mời/đồng ý kết bạn, lượt thích mới và bình luận. Ảnh tải lên được lưu trong `app/static/uploads/`; nội dung bài viết đã lọc được lưu trong `Post.content` ở Memgraph. Tìm kiếm bài viết sử dụng phần văn bản đã bỏ định dạng. Thông báo được lưu trong Memgraph; lời mời đang chờ cũ cũng được đồng bộ vào chuông một lần nếu chưa có thông báo. Chuông cập nhật định kỳ. Hủy kết bạn xóa quan hệ `FRIEND` khỏi Memgraph sau khi người dùng xác nhận. Admin có ba mục riêng: **Người dùng** để thêm người mới cùng tài khoản đăng nhập, tìm, lọc, khóa/mở khóa tài khoản; **Bài viết** để tìm, lọc, xóa bài; và **Đồ thị DB** để xem thống kê node/quan hệ, tìm hồ sơ, trực quan hóa các bạn trực tiếp cùng thông tin tài khoản/bài viết/bình luận. Mã hồ sơ được giữ ẩn trên giao diện; chọn nút trên sơ đồ để chuyển vùng quan sát. Người mới bắt đầu với 0 bạn bè và có thể gửi lời mời kết bạn. Chức năng tin nhắn chưa được triển khai.

## Kiểm thử tự động qua dòng lệnh

Các test nhỏ ở `tests/test_business_flows.py` gọi Flask test client trực tiếp, không mở trình duyệt và không cần chạy máy chủ web. Mỗi test bao phủ một luồng riêng: đăng nhập/phiên; tạo tài khoản trùng; CRUD bài và tìm kiếm; like; bình luận; gửi/hủy/gửi lại lời mời; chấp nhận/hủy kết bạn; đọc thông báo; Admin xóa bài; Admin khóa/mở khóa tài khoản. Test kết nối Memgraph thật, tạo tối đa hai tài khoản tạm tại một thời điểm và dọn dữ liệu do chính test tạo; không xóa hay reset graph.

Chạy từ thư mục `app` trong PowerShell. Chỉ cần Memgraph và môi trường Python; Flask web server không cần bật:

```powershell
$env:RUN_MEMGRAPH_INTEGRATION = "1"
$env:TEST_ADMIN_USERNAME = "admin"
$env:TEST_ADMIN_PASSWORD = "12345678"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
Remove-Item Env:RUN_MEMGRAPH_INTEGRATION
Remove-Item Env:TEST_ADMIN_USERNAME
Remove-Item Env:TEST_ADMIN_PASSWORD
```

`12345678` là mật khẩu Admin mặc định của database demo; nếu đã đổi mật khẩu thì thay dòng đó bằng mật khẩu hiện tại. Không chép nguyên một chuỗi hướng dẫn đặt trong dấu `<...>` vào biến môi trường. Test kiểm tra kết nối và đăng nhập Admin trước khi chạy các case; nếu sai thông tin, dừng sớm với lý do rõ ràng thay vì báo lỗi lặp lại cho mọi case. Nếu không bật `RUN_MEMGRAPH_INTEGRATION=1`, test được skip để tránh tự ý kết nối hoặc ghi vào database.

## Mô hình graph ứng dụng và kiểm chứng trong Memgraph Lab

Để xem mô hình graph đầy đủ hiện có (nhãn node, loại quan hệ, chiều quan hệ, số lượng và thuộc tính), mở **Query execution**, chạy truy vấn sau rồi chọn **Graph results**:

```cypher
CALL meta_util.schema(true)
YIELD nodes, relationships
RETURN nodes, relationships;
```

Truy vấn cũng được lưu tại `database/demo_schema.cypher`. Nếu `meta_util` không khả dụng trong Memgraph đang chạy, mở mục **Graph schema** ở thanh bên Memgraph Lab và chọn **Reload**; có thể chạy `SHOW SCHEMA INFO;` để kiểm tra dạng bảng.

Mô hình nghiệp vụ được triển khai bằng các node `Account`, `Person`, `Post`, `Comment`, `Notification` và các quan hệ `HAS_PROFILE`, `FRIEND`, `FRIEND_REQUEST`, `POSTED`, `LIKED`, `WROTE`, `ON_POST`, `FOR`. Schema introspection mô tả những kiểu đang có trong dữ liệu hiện tại; nếu chưa phát sinh bình luận hoặc lượt thích thì các kiểu tương ứng có thể chưa xuất hiện trong kết quả thống kê.

Đăng hoặc sửa bài trên web, rồi chạy:

```cypher
MATCH (author:Person)-[:POSTED]->(post:Post)
RETURN author.id AS authorId, post.postId AS postId, post.content AS content,
       post.createdAt AS createdAt, post.updatedAt AS updatedAt
ORDER BY createdAt DESC LIMIT 20;
```

Kiểm tra lượt thích và bình luận:

```cypher
MATCH (person:Person)-[liked:LIKED]->(post:Post)
RETURN person.id AS personId, post.postId AS postId, liked.createdAt AS likedAt
ORDER BY likedAt DESC LIMIT 20;
```

```cypher
MATCH (author:Person)-[:WROTE]->(comment:Comment)-[:ON_POST]->(post:Post)
RETURN author.id AS authorId, comment.content AS comment, post.postId AS postId
ORDER BY comment.createdAt DESC LIMIT 20;
```

Kiểm tra tài khoản và quan hệ với hồ sơ:

```cypher
MATCH (account:Account {role: 'USER'})-[:HAS_PROFILE]->(person:Person)
RETURN count(DISTINCT account) AS userAccounts, count(DISTINCT person) AS linkedPeople;
```

Kết quả sau đồng bộ ban đầu: `userAccounts = 4039`, `linkedPeople = 4039`. Khi Admin thêm người dùng mới, cả hai số tăng thêm 1. Kiểm tra Admin:

```cypher
MATCH (account:Account {role: 'ADMIN'})
OPTIONAL MATCH (account)-[:HAS_PROFILE]->(person:Person)
RETURN account.username AS username, count(person) AS socialProfiles;
```

Kết quả mong đợi: một dòng `admin`, `socialProfiles = 0`.
