# Circle web demo

Circle là ứng dụng Flask kết nối Memgraph qua Bolt, dùng để minh họa thao tác đọc/ghi trên mạng xã hội đồ thị. README này mô tả code hiện tại; hướng dẫn cài đặt, tài khoản mẫu và kịch bản kiểm chứng nằm trong [`RUNNING-DEMO.md`](RUNNING-DEMO.md).

## Phạm vi hiện có

- Đăng nhập/đăng xuất, phiên đăng nhập được lưu qua refresh; phân quyền `ADMIN` và `USER`.
- Bảng tin, tạo/sửa/xóa bài viết; trình soạn thảo nội dung định dạng và tải ảnh.
- Thích bài một chiều (không có unlike), bình luận, sửa/xóa bình luận.
- Tìm người dùng và tìm bài viết theo từ khóa.
- Gửi, chấp nhận, hủy lời mời kết bạn; hủy kết bạn.
- Gợi ý bạn bè theo số bạn chung.
- Thông báo lời mời/đồng ý kết bạn, lượt thích và bình luận; đánh dấu đã đọc.
- Quản trị viên tạo/khóa/mở khóa tài khoản, xem/lọc người dùng và xóa bài viết.
- Admin có tab **Đồ thị DB**: thống kê node/quan hệ, tìm hồ sơ, xem sơ đồ các kết nối trực tiếp và thông tin bài viết/bình luận/tài khoản của hồ sơ đã chọn; có thể kéo để di chuyển và zoom bằng con lăn hoặc nút điều khiển.

Tin nhắn chưa được triển khai. Tài khoản Admin là tài khoản quản trị riêng, không có hồ sơ `Person`; tài khoản `USER` liên kết hồ sơ bằng `HAS_PROFILE`. Mật khẩu trong Memgraph được lưu dạng hash. Dataset SNAP chỉ có mã nút và quan hệ, tên hiển thị trên giao diện là dữ liệu demo được tạo, không phải thông tin Facebook thật.

## Kiến trúc dữ liệu

`app.py` xử lý API và truy vấn Cypher qua Neo4j Python driver. Memgraph là nguồn dữ liệu cho tài khoản, hồ sơ, quan hệ, bài viết, lượt thích, bình luận và thông báo. HTML/CSS/JavaScript trong `static/` cung cấp giao diện. Ảnh tải lên được lưu cục bộ trong `static/uploads/`; nội dung bài được lọc và lưu trong `Post.content`.

Các test nghiệp vụ nhỏ chạy từ dòng lệnh qua Flask test client và Memgraph được mô tả trong `RUNNING-DEMO.md`; schema, truy vấn phân tích, nạp và export dữ liệu ở thư mục `../database/`.
