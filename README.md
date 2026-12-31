# Circle — phân tích mạng lưới xã hội trên Memgraph

[Tiếng Việt](#tiếng-việt) · [English](#english)

---

## Tiếng Việt

Circle là dự án môn NoSQL tìm hiểu **Memgraph Lab** và xây dựng ứng dụng mạng xã hội minh họa trên cơ sở dữ liệu đồ thị **Memgraph**. Hệ thống lưu hồ sơ, bài viết và quan hệ bạn bè, đồng thời đề xuất kết nối dựa trên số bạn chung.

### Tính năng

- **Người dùng:** đăng nhập, xem bảng tin, đăng và quản lý bài viết, thích, bình luận, tìm kiếm người dùng và bài viết.
- **Kết bạn:** gửi, hủy, chấp nhận lời mời, hủy kết bạn và nhận thông báo.
- **Quản trị:** quản lý tài khoản, tìm và xóa bài viết, xem thống kê và trực quan hóa mạng lưới.
- **Phân tích:** xếp hạng gợi ý theo số bạn chung bằng truy vấn Cypher.

### Chạy nhanh trên Windows

Cần Docker Desktop, Python và trình duyệt. Mở PowerShell tại thư mục gốc dự án.

1. Khởi động container Memgraph đã có:

   ```powershell
   docker start memgraph-platform
   ```

   Nếu chưa có container, xem [hướng dẫn nạp dữ liệu](database/README.md) để tạo và nạp graph. Mở Memgraph Lab tại http://localhost:3000.

2. Sau khi nạp dữ liệu, tạo môi trường Python và đồng bộ tài khoản mẫu:

   ```powershell
   Set-Location .\app
   py -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe app.py --init-demo-accounts
   .\.venv\Scripts\python.exe app.py
   ```

   Lệnh khởi tạo có thể đặt lại mật khẩu của tài khoản tự sinh. Nếu đã có tài khoản và muốn giữ mật khẩu hiện tại, bỏ qua lệnh này.

3. Mở http://127.0.0.1:5000. Xem [hướng dẫn demo](app/RUNNING-DEMO.md) để biết tài khoản mẫu và cách kiểm tra dữ liệu trong Lab.

### Cấu trúc dự án

| Thành phần | Nội dung |
| --- | --- |
| [app/](app/README.md) | Backend Flask, giao diện web và kiểm thử |
| [database/](database/README.md) | Dataset SNAP, CSV, Cypher, chỉ mục và hướng dẫn nạp |
| [analysis/](analysis/README.md) | Đối chiếu đề cương và tiêu chí báo cáo |
| [docs/](docs/README.md) | Tài liệu và hình minh họa |

### Dữ liệu và kiểm thử

Dataset SNAP Facebook Combined cung cấp quan hệ bạn bè đã ẩn danh. Tên hiển thị và bài viết mẫu được tạo để minh họa. Ảnh người dùng tải lên được lưu cục bộ trong thư mục ứng dụng.

Các test luồng nghiệp vụ nằm trong `app/tests/`. Xem cách chạy với Memgraph trong [hướng dẫn demo](app/RUNNING-DEMO.md).

---

## English

Circle is a NoSQL course project exploring **Memgraph Lab** and implementing a social network demo backed by the **Memgraph** graph database. It stores profiles, posts and friendships, and recommends connections based on mutual friends.

### Features

- **Users:** sign in, browse the feed, manage posts, like, comment, and search for people and posts.
- **Friendships:** send, cancel and accept requests, remove friends, and receive notifications.
- **Administration:** manage accounts, find and delete posts, view statistics and explore the friendship graph.
- **Analysis:** rank friend recommendations by mutual friend count using Cypher.

### Quick start on Windows

Install Docker Desktop and Python, then open PowerShell in the project root.

1. Start the existing Memgraph container:

   ```powershell
   docker start memgraph-platform
   ```

   For a new container and graph import, follow the [database guide](database/README.md). Open Memgraph Lab at http://localhost:3000.

2. Once the graph is loaded, create the Python environment and initialize demo accounts:

   ```powershell
   Set-Location .\app
   py -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   .\.venv\Scripts\python.exe app.py --init-demo-accounts
   .\.venv\Scripts\python.exe app.py
   ```

   Account initialization can reset passwords for generated accounts. Skip that command if you want to keep their existing passwords.

3. Open http://127.0.0.1:5000. The [demo guide](app/RUNNING-DEMO.md) lists sample accounts and explains how to verify changes in Lab.

### Project structure

| Component | Contents |
| --- | --- |
| [app/](app/README.md) | Flask backend, web interface and tests |
| [database/](database/README.md) | SNAP dataset, CSV files, Cypher, indexes and import guide |
| [analysis/](analysis/README.md) | Course outline and report criteria |
| [docs/](docs/README.md) | Project documentation and illustrations |

### Data and tests

The SNAP Facebook Combined dataset provides anonymized friendship links. Display names and seed posts are illustrative. Uploaded images are stored locally in the application directory.

Business workflow tests are in `app/tests/`. See the [demo guide](app/RUNNING-DEMO.md) for instructions on running them with Memgraph.
