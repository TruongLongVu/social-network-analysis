# Khung báo cáo và checklist đề tài Memgraph

Tài liệu này dùng để đối chiếu báo cáo với đề tài số 7 và thang điểm trong file yêu cầu môn học. Đây là khung chuẩn bị báo cáo, không thay thế nội dung báo cáo cuối cùng. Chỉ đánh dấu **Đã có trong dự án** khi có mã nguồn/tài liệu tương ứng; kết quả chạy, ảnh chụp và phần phân tích phải được nhóm bổ sung sau khi thực nghiệm.

## 1. Đề tài và phạm vi

**Đề tài:** Tìm hiểu Memgraph Lab để quản trị và trực quan hóa cơ sở dữ liệu đồ thị Memgraph cho hệ thống phân tích mạng lưới quan hệ xã hội và đề xuất kết nối bạn bè; xây dựng ứng dụng minh họa.

Trọng tâm báo cáo cần thể hiện cả ba phần: tìm hiểu công cụ Memgraph Lab, thiết kế và thao tác CSDL đồ thị Memgraph, và ứng dụng web minh họa có kết nối thật tới CSDL. Website là phương tiện kiểm chứng nghiệp vụ đọc/ghi; nội dung học thuật chính vẫn là mô hình đồ thị, Cypher, quản trị CSDL và truy vấn phân tích.

## 2. Đối chiếu thang điểm

| Hạng mục theo thang điểm | Nội dung cần có trong báo cáo/minh chứng | Trạng thái dự án hiện tại |
|---|---|---|
| Tìm hiểu lý thuyết và cài đặt Tool | Tổng quan Graph Database, Memgraph, Memgraph Lab; kiến trúc/kết nối; yêu cầu cài đặt và hướng dẫn khởi chạy | **Một phần.** Có hướng dẫn chạy trong [`database/README.md`](../database/README.md); phần lý thuyết và ảnh cài đặt cần viết/bổ sung vào báo cáo. |
| Trình bày chức năng Tool | Mô tả các chức năng Memgraph Lab thực sự sử dụng: kết nối, Cypher editor, xem kết quả dạng bảng/đồ thị, Graph Style (nếu dùng), quản lý dữ liệu | **Cần bổ sung.** Cần chụp và chú thích màn hình thao tác thực tế trên Lab. |
| So sánh Tool với GUI Tool khác | Chọn một công cụ giao diện quản trị/khai thác phù hợp; so sánh theo kết nối, truy vấn, trực quan hóa, quản trị và mức phù hợp đề tài | **Chưa có.** Cần chọn công cụ so sánh và đưa ra nhận xét dựa trên tài liệu/kiểm chứng, không chỉ liệt kê. |
| Nêu ưu điểm của Tool với loại CSDL | Giải thích Memgraph Lab hỗ trợ làm việc với property graph/Memgraph như thế nào; liên hệ trực tiếp với đề tài | **Cần bổ sung.** Phân biệt ưu điểm của Memgraph (DBMS) với tính năng của Memgraph Lab (GUI). |
| Tạo Database | Trình bày khởi tạo/chọn instance và cấu trúc node, relationship, property; giải thích mô hình hóa | **Đã có cấu trúc; minh chứng cần bổ sung.** Schema mô tả trong [`database/README.md`](../database/README.md), import tại [`database/import_data.cypher`](../database/import_data.cypher). |
| Insert dữ liệu đầy đủ cho ứng dụng | Trình bày nguồn SNAP, chuẩn bị CSV, nạp Person/Friend và dữ liệu demo; xác minh số lượng sau nạp | **Đã có mã nạp.** Kỳ vọng dữ liệu gốc là 4.039 Person, 88.234 FRIEND SNAP và 3 bài seed; cần chạy lại/ghi nhận kết quả và ảnh Lab trong báo cáo. |
| Truy vấn cơ bản | Đếm node/cạnh, đọc hồ sơ/bài viết, tìm quan hệ; giải thích kết quả và cú pháp Cypher | **Đã có truy vấn mẫu.** Xem [`database/queries.cypher`](../database/queries.cypher) và [`database/demo_schema.cypher`](../database/demo_schema.cypher); cần chọn truy vấn, chạy trên Lab, lưu ảnh/kết quả và diễn giải. |
| Truy vấn nâng cao theo yêu cầu ứng dụng | Degree, bạn chung, xếp hạng gợi ý; nêu điều kiện loại bạn hiện tại/lời mời và kiểm thử trường hợp mẫu | **Đã có truy vấn/phần nghiệp vụ.** Query phân tích mẫu ở `database/queries.cypher`; endpoint gợi ý trong `app/app.py`. Cần trình bày thuật toán, độ đúng, kết quả thử và giới hạn. |
| Import/export dữ liệu; backup/restore | Quy trình thao tác trên Memgraph, tệp/lệnh dùng, kiểm tra dữ liệu trước-sau; nêu rủi ro và cách khôi phục | **Đã có hướng dẫn và tệp truy vấn.** Nạp ở `database/import_data.cypher`, CSV export ở `database/export_queries.cypher`, logical backup/restore qua Lab được hướng dẫn trong `database/README.md`; nhóm vẫn cần thực hiện và lưu minh chứng thực tế. |
| Truy vấn cơ bản/nâng cao trên GUI Tool | Thực thi truy vấn trực tiếp bằng Memgraph Lab, thể hiện kết quả bảng/đồ thị và đối chiếu với ứng dụng | **Có câu lệnh; minh chứng chạy Lab cần thu thập.** Mỗi truy vấn trong báo cáo cần có mục tiêu, câu lệnh, ảnh/kết quả và nhận xét. |
| Kết nối CSDL với phần mềm ứng dụng | Sơ đồ kiến trúc, cấu hình kết nối Bolt, luồng request → Flask → Cypher → Memgraph → response/UI | **Đã triển khai.** Flask dùng Neo4j Bolt driver để kết nối Memgraph; hướng dẫn ở [`app/RUNNING-DEMO.md`](../app/RUNNING-DEMO.md). Cần chụp luồng chạy và chứng minh ghi/đọc cùng dữ liệu. |
| Demo nghiệp vụ: quản trị người dùng | Tài khoản/role, đăng nhập, tạo tài khoản, khóa/mở khóa; giải thích dữ liệu Account liên kết Person | **Đã triển khai.** Có một Admin tách biệt với hồ sơ xã hội và tài khoản USER liên kết Person; cần chuẩn bị kịch bản demo và ảnh trước/sau. |
| Demo nghiệp vụ: thêm/xóa/sửa dữ liệu CSDL | Chỉ ra thao tác nào tạo, cập nhật, xóa node/relationship/property; kiểm chứng trên Lab | **Đã triển khai một phần theo nghiệp vụ.** Có tạo/sửa/xóa bài và bình luận, like một chiều, gửi/nhận/hủy lời mời, hủy kết bạn, quản trị tài khoản/bài viết. Nêu rõ giới hạn và kiểm tra từng thao tác trong DB. |
| Demo nghiệp vụ theo bài toán | Mô tả cách mạng bạn bè được dùng để phân tích và đề xuất kết nối | **Đã triển khai.** Gợi ý dựa trên bạn chung; cần chứng minh bằng một tài khoản cụ thể, các bạn chung và ứng viên được xếp hạng. |
| Chức năng hỗ trợ | Tìm người/bài viết, thông báo; nêu những gì hỗ trợ demo và cách dữ liệu được lưu | **Đã triển khai.** Tìm người/bài, chuông thông báo. Tin nhắn chưa triển khai, không đưa vào danh sách tính năng hoàn thành. |
| Báo cáo, thuyết trình và nộp sản phẩm | Báo cáo đúng chính tả/định dạng, tự tin trả lời; nộp Word, PowerPoint, source code; phân công và đánh giá đóng góp nhóm | **Cần nhóm chuẩn bị.** PDF yêu cầu báo cáo khoảng 50–60 trang, Times New Roman 13, giãn dòng 1.5; xác nhận lại với giảng viên nếu có hướng dẫn mới hơn. |

## 3. Cấu trúc báo cáo đề xuất

### Chương 1. Giới thiệu đề tài

- Bối cảnh và lý do chọn mạng lưới xã hội dạng đồ thị.
- Mục tiêu, phạm vi, đối tượng và phương pháp thực hiện.
- Bài toán: quản lý hồ sơ/mối quan hệ, tương tác bài viết và đề xuất bạn bè.
- Sản phẩm nhóm xây dựng và giới hạn demo.

### Chương 2. Cơ sở lý thuyết và công cụ

- NoSQL và Graph Database; node, relationship, label, property, property graph.
- Memgraph: đặc điểm và vai trò trong kiến trúc.
- Memgraph Lab: các chức năng được sử dụng, quy trình kết nối và thao tác.
- Cypher và các mẫu truy vấn dùng trong đề tài.
- So sánh Memgraph Lab với một GUI Tool khác theo tiêu chí rõ ràng.
- Ưu điểm/hạn chế khi dùng Memgraph cho mạng lưới quan hệ xã hội.

### Chương 3. Phân tích và thiết kế cơ sở dữ liệu

- Yêu cầu dữ liệu và nghiệp vụ.
- Nguồn SNAP Facebook Combined, cách chuẩn hóa CSV và giới hạn dữ liệu ẩn danh.
- Sơ đồ đồ thị và từ điển node/relationship/property.
- Giải thích `Person`, `Account`, `Post`, `Comment`, `Notification` và các quan hệ `FRIEND`, `POSTED`, `LIKED`, `WROTE`, `ON_POST`, `FRIEND_REQUEST`, `HAS_PROFILE`, `FOR`.
- Quy tắc định danh, tính duy nhất, thời gian và phân quyền.

### Chương 4. Xây dựng và quản trị dữ liệu trên Memgraph

- Khởi chạy Memgraph Platform/Lab và kết nối Bolt.
- Tạo/nạp dữ liệu: mô tả CSV và các bước import.
- Truy vấn cơ bản: thống kê dữ liệu và đọc quan hệ/bài viết.
- Truy vấn nâng cao: degree, bạn chung, ứng viên kết bạn và xếp hạng.
- Import/export, backup/restore; kiểm tra tính toàn vẹn sau khôi phục.
- Mỗi nội dung có câu lệnh, ảnh kết quả Lab và giải thích kết quả.

### Chương 5. Ứng dụng minh họa và tích hợp

- Kiến trúc và công nghệ; luồng giao tiếp từ trình duyệt qua Flask tới Memgraph.
- Đăng nhập và vai trò Admin/USER.
- Bảng tin: tạo/sửa/xóa bài, like một chiều, bình luận.
- Quan hệ xã hội: tìm người, gửi/nhận/hủy lời mời, chấp nhận, hủy kết bạn.
- Đề xuất bạn bè dựa trên bạn chung; giải thích truy vấn và quy tắc xếp hạng.
- Tìm kiếm bài viết và thông báo.
- Màn hình quản trị tài khoản/bài viết.

### Chương 6. Kiểm thử, kết quả và đánh giá

- Môi trường, phiên bản, dữ liệu và kịch bản kiểm thử.
- Kịch bản: đăng nhập; tạo bài; like; bình luận; gửi/chấp nhận lời mời; hủy kết bạn; quản trị/xóa dữ liệu.
- Với mỗi kịch bản: trạng thái trước, thao tác UI, truy vấn xác minh trên Lab, trạng thái sau, kết luận.
- Kết quả phân tích mạng và ví dụ gợi ý có giải thích bạn chung.
- Đánh giá ưu/nhược điểm, giới hạn của dữ liệu/thuật toán, vấn đề hiệu năng quan sát được.

### Kết luận và hướng phát triển

- Tóm tắt phần hoàn thành so với mục tiêu/thang điểm.
- Hướng phát triển khả thi; tách rõ tính năng hiện có với ý tưởng tương lai.

### Tài liệu tham khảo và phụ lục

- Trích dẫn tài liệu công cụ, lý thuyết, dataset và nguồn tham khảo; diễn giải bằng lời của nhóm, không sao chép.
- Phụ lục: hướng dẫn chạy, truy vấn Cypher, bộ test, phân công thành viên, ảnh/video demo và danh sách file nộp.

## 4. Kịch bản kiểm thử đọc/ghi phải có trong báo cáo

| Thao tác trên web | Dữ liệu/quan hệ cần kiểm tra trên Memgraph Lab |
|---|---|
| Đăng bài | `Person-[:POSTED]->Post`, nội dung và thời điểm tạo |
| Sửa/xóa bài | Thay đổi property hoặc xóa `Post` cùng quan hệ liên quan theo thiết kế |
| Thích bài | `Person-[:LIKED]->Post`; thử bấm lặp để xác nhận không tạo quan hệ trùng |
| Bình luận | `Person-[:WROTE]->Comment-[:ON_POST]->Post`; sửa/xóa bình luận |
| Gửi lời mời | `FRIEND_REQUEST` ở trạng thái `PENDING` và thông báo tới người nhận |
| Chấp nhận/hủy lời mời | Cập nhật trạng thái lời mời; khi chấp nhận phải có `FRIEND` |
| Hủy kết bạn | Quan hệ `FRIEND` tương ứng bị xóa |
| Tạo tài khoản người dùng | `Account` mới liên kết hồ sơ bằng `HAS_PROFILE`; mật khẩu trong DB là hash |
| Đề xuất bạn bè | Truy vấn trả ứng viên không phải bạn trực tiếp, kèm số bạn chung |

Ẩn thông tin định danh nội bộ trên giao diện báo cáo/demo khi không cần thiết; khi chụp Lab có thể dùng mã hồ sơ để chứng minh quan hệ nhưng phải giải thích đây là khóa kỹ thuật, không phải tên người thật. Dataset SNAP không chứa hồ sơ Facebook thật.

## 5. Việc cần làm tiếp theo

1. Bổ sung chương lý thuyết Memgraph/Memgraph Lab, ảnh cài đặt và bảng so sánh GUI Tool.
2. Chạy các truy vấn trong Memgraph Lab, chụp kết quả có chú thích; ghi lại số liệu thực tế tại thời điểm chạy.
3. Hoàn thiện và thực nghiệm quy trình export, backup, restore; bổ sung lệnh và ảnh minh chứng.
4. Lập bảng test từng nghiệp vụ web, đối chiếu DB trước/sau bằng Cypher.
5. Chạy ví dụ gợi ý bạn bè, giải thích ứng viên và số bạn chung; bổ sung đánh giá/giới hạn.
6. Viết báo cáo đủ các phần, trích dẫn tài liệu, chuẩn hóa định dạng, phân công đóng góp và chuẩn bị slide/source code.

## 6. Tệp dự án nên dùng làm nguồn nội dung

- Schema, nạp/index/export và vận hành DB: [`database/README.md`](../database/README.md), [`database/import_data.cypher`](../database/import_data.cypher), [`database/indexes.cypher`](../database/indexes.cypher), [`database/export_queries.cypher`](../database/export_queries.cypher), [`database/queries.cypher`](../database/queries.cypher), [`database/demo_schema.cypher`](../database/demo_schema.cypher).
- Hướng dẫn chạy web, tài khoản demo và chức năng: [`app/RUNNING-DEMO.md`](../app/RUNNING-DEMO.md).
- Backend, API, truy vấn Cypher và quy tắc nghiệp vụ: [`app/app.py`](../app/app.py).
- README trong `app/README.md` là tài liệu kế hoạch ban đầu, một số nội dung không còn khớp ứng dụng hiện tại; nên lấy `app/RUNNING-DEMO.md` và mã nguồn làm căn cứ triển khai báo cáo.

## Lưu ý về trạng thái

README này đối chiếu **tệp dự án** với thang điểm; nó không xác nhận nhóm đã hoàn thành phần trình bày hoặc đã chạy/kiểm thử mọi bước. Trước khi nộp, thay các trạng thái “cần bổ sung” bằng bằng chứng thực tế, số liệu ghi nhận, ảnh chụp và kết quả kiểm thử. Nếu chức năng hoặc dữ liệu thay đổi, cập nhật lại README và báo cáo theo phiên bản cuối.
