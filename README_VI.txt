MHBN HOST 3.0 — HƯỚNG DẪN CÀI ĐẶT
================================

BẢN NÀY SỬA CÁC ĐIỂM:
- Một website User có nút OWNER ở thanh trên cùng.
- User đăng ký, tự tạo Paper server; Owner đăng nhập bằng mật khẩu riêng.
- Server User tạo tự xuất hiện trong Owner Panel vì cùng một PostgreSQL.
- Agent tải Paper theo PaperMC Fill API v3, tạo thư mục riêng theo ID.
- RAM mặc định 3.5 GB.
- Mỗi server được cấp port riêng bắt đầu từ 25565.
- Owner xem tất cả server, vào console, start/stop/restart, chỉnh RAM, xóa server.
- User chỉ xem và quản lý server của chính mình.
- Có upload plugin .jar tối đa 8 MB.
- API /api/agent/jobs được khai báo trực tiếp trong app.py; /health để kiểm tra deploy.

A. GITHUB + RENDER
1. Giải nén MHBN-HOST-3.0.zip.
2. Tạo GitHub repository mới, upload TOÀN BỘ nội dung bên trong thư mục.
3. Render -> New -> Blueprint -> chọn repository -> Apply.
4. Blueprint tạo 1 Web Service tên mhbn-host và 1 PostgreSQL.
5. Trong Render -> mhbn-host -> Environment, đặt OWNER_PASSWORD thành mật khẩu Owner dài, riêng tư.
   AGENT_TOKEN và SECRET_KEY được Render tạo tự động từ render.yaml.
6. Chờ deploy xong. URL dạng https://mhbn-host.onrender.com.
7. Mở URL/health: phải thấy JSON có ok=true và agent_endpoint=/api/agent/jobs.
8. Mở URL/api/agent/jobs trên trình duyệt không gửi token: phải trả 401 (hoặc 503 nếu chưa cấu hình token), KHÔNG được là 404.

LƯU Ý CHI PHÍ:
- Blueprint dùng Render Starter Web Service và PostgreSQL basic-256mb; có thể phát sinh phí.
- Nếu tài khoản Render không cho dùng plan trong YAML, chọn plan phù hợp trong Dashboard trước khi deploy.
- Không commit mật khẩu Owner, AGENT_TOKEN hoặc SECRET_KEY vào GitHub.

B. WINDOWS HOST AGENT
Yêu cầu: Windows 10/11, Python 3.10+, Java 21+, Internet và ổ D: (hoặc sửa đường dẫn).
1. Giải nén cùng ZIP trên máy host.
2. Copy agent-config.example.bat thành agent-config.bat.
3. Mở agent-config.bat bằng Notepad:
   FROSTHOST_URL=https://URL-RENDER-CUA-BAN.onrender.com
   AGENT_TOKEN=giá trị AGENT_TOKEN trong Render Environment
   FROSTHOST_ROOT=D:\MHBN-HOST\SERVERS
4. Lưu file. Chạy START-AGENT.bat.
5. CMD phải hiện MHBN HOST AGENT 3.0 và URL đúng. Không đóng cửa sổ CMD.
6. Máy host phải bật và Agent phải chạy thì Paper server mới được tạo/điều khiển.

C. SỬ DỤNG
1. Gửi URL Render cho bạn bè.
2. Bạn bè đăng ký, đăng nhập, chọn phiên bản Paper, cấu hình, xác nhận EULA và bấm tạo server.
3. Server lập tức xuất hiện trong Owner Panel ở nút OWNER phía trên.
4. Agent tải Paper STABLE từ PaperMC, tạo:
   D:\MHBN-HOST\SERVERS\<server_id>\
   gồm server.jar, server.properties, eula.txt, plugins và README.txt.
5. User quản lý server của mình; Owner có thể quản lý mọi server.

D. KIỂM TRA LỖI 404 API
- URL Agent phải là gốc website Render, không thêm /api.
- Ví dụ FROSTHOST_URL=https://mhbn-host.onrender.com
- Endpoint đầy đủ do Agent tự nối: /api/agent/jobs
- Nếu /health không hiện MHBN HOST 3.0, Render đang chạy nhầm repository/branch/root directory.
- Nếu /api/agent/jobs trả 401 trên trình duyệt, đó là bình thường: endpoint có bảo vệ token.
- Nếu 404, kiểm tra Render deploy đúng commit chứa app.py trong ZIP này và Root Directory để trống nếu app.py ở thư mục gốc repository.

E. QUAN TRỌNG
- Render chỉ chạy website/database; không thể tự ghi vào ổ D:. Agent Windows là cầu nối bắt buộc.
- Các server dùng port riêng 25565, 25566, 25567... nhưng cần cấu hình firewall/port-forward hoặc cùng mạng Radmin để người chơi kết nối.
- Agent hiện hỗ trợ nhiều process Paper đồng thời; mỗi server mặc định dùng tối đa 3.5 GB RAM. Chỉ bật số server phù hợp RAM thật của máy host.
- Không tắt Agent khi đang vận hành. Không gửi AGENT_TOKEN hoặc mật khẩu Owner cho User.
- EULA: User phải tự xác nhận đã đọc và đồng ý; Agent chỉ ghi eula=true sau xác nhận đó.
- Bản 3.0 là bản nâng cấp thử nghiệm. Chưa có backup tự động, giới hạn CPU bằng hệ điều hành, SFTP/file manager đầy đủ, MFA hay billing.
