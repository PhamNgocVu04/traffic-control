import os

# Mac dinh dung SQLite de ca nhom chay ngay khong can cai PostgreSQL.
# Khi dung PostgreSQL: set bien moi truong
#   DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/traffic
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./traffic.db")

# Thong so an toan den tin hieu (theo tieu chi nghiem thu US-02, US-03)
GREEN_MIN = 10      # giay
GREEN_MAX = 60      # giay
YELLOW_TIME = 3     # giay, co dinh

# Sprint 2: nhan dien xe
YOLO_MODEL = os.getenv("YOLO_MODEL", "yolov8n.pt")
YOLO_CONF = 0.15            # nguong tin cay toi thieu
# Xe buyt/xe tai de bi nham voi mai nha nhin tu tren cao -> doi hoi tin cay cao hon
CLASS_CONF = {"car": 0.15, "motorbike": 0.15, "bus": 0.4, "truck": 0.4}
MAX_BOX_RATIO = 0.25        # box lon hon 3% khung hinh -> khong phai xe (mai nha, bai dat)
DETECT_EVERY_N_FRAMES = 5   # 10 khung/giay -> nhan dien 2 lan/giay moi camera
SAVE_COUNT_SECONDS = 5      # bao lau ghi so xe vao bang traffic_counts 1 lan

# Sprint 3: dieu khien Auto
SMOOTH_WINDOW = 5           # lay trung binh 5 lan dem gan nhat cho so lieu on dinh
FIXED_GREEN = 30            # giay xanh co dinh khi khong co so lieu camera (du phong)
CONTROL_TICK = 0.5          # giay; vong dieu khien kiem tra den bao lau 1 lan

# Sprint 4: giam sat thoi gian thuc va canh bao un tac
CONGESTION_DENSITY = 20.0   # mat do quy doi (PCU) cua 1 cap huong tu muc nay tro len = un tac
CONGESTION_CYCLES = 2       # vuot nguong lien tiep 2 chu ky den moi canh bao (tranh bao nham)
WS_PUSH_SECONDS = 1.0       # WebSocket day du lieu len dashboard moi 1 giay

# Sprint 6: do van toc (xem app/vision/speed.py)
SPEED_WINDOW = 1.5          # giay (thoi gian video): tinh van toc tren cac vi tri trong 1.5 giay gan nhat
SPEED_MIN_SPAN = 0.6        # can theo duoc xe it nhat 0.6 giay moi bao van toc (tranh so nhay)
SPEED_MAX_KMH = 200         # lon hon muc nay coi nhu ghep nham xe -> bo qua
SPEED_STOP_KMH = 5          # duoi muc nay coi nhu xe dung yen (rung khung xe gay ra vai km/h)
