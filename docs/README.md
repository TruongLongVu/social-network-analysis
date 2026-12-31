# Tài liệu và minh chứng báo cáo

Khung báo cáo và đối chiếu thang điểm đang ở [`analysis/README.md`](../analysis/README.md). README này là checklist thu thập tài liệu thực nghiệm để báo cáo phản ánh đúng phiên bản code.

## Minh chứng cần lưu

- Thông tin phiên bản Memgraph/Memgraph Lab và ảnh kết nối tới đúng instance.
- Ảnh schema và kết quả đếm sau nạp dữ liệu.
- Kết quả truy vấn cơ bản/nâng cao trong `database/queries.cypher` và ảnh trực quan đồ thị.
- Ảnh thao tác import/export, quy trình backup/restore và kết quả xác minh sau restore.
- Sơ đồ kiến trúc request → Flask → Cypher/Bolt → Memgraph → giao diện.
- Bảng test nghiệp vụ: thao tác UI, câu Cypher kiểm tra, kết quả trước/sau.
- Kịch bản gợi ý bạn bè có ứng viên và số bạn chung giải thích được.
- So sánh Memgraph Lab với một GUI Tool khác bằng nguồn tham khảo có trích dẫn.
- Phân công đóng góp thực tế, slide, danh sách source code và ảnh/video demo.

## Quy ước lưu kết quả

Ghi rõ ngày chạy, phiên bản, instance/dataset và tài khoản demo. Không thay kết quả thực nghiệm bằng số “kỳ vọng”; nếu kết quả lệch, giữ lại số đo và giải thích nguyên nhân. Không đưa mật khẩu thật, secret key hoặc thông tin riêng tư vào ảnh báo cáo. Tên trên dataset SNAP là placeholder, không phải danh tính người dùng Facebook.

Không có ảnh/kết quả thực nghiệm nào được tạo sẵn trong thư mục này. Nhóm bổ sung bằng chứng sau khi chạy thử trên Memgraph Lab và web demo.
