# 圖書館管理系統 — 運維手冊

## 項目概述

一個輕量級圖書館管理系統，支持書籍添加/刪除、借書/還書功能，無需登錄即可使用。

| 項目 | 說明 |
|------|------|
| 後端 | Python FastAPI |
| 前端 | 純 HTML/CSS/JS（由後端靜態服務） |
| 數據庫 | PostgreSQL 16 |
| 部署方式 | Docker Compose |
| 訪問端口 | 8080 |

---

## 目錄結構

```
library-system/
├── app/
│   ├── main.py          # FastAPI 後端主程序
│   ├── requirements.txt # Python 依賴
│   ├── Dockerfile       # 應用容器構建文件
│   └── static/
│       └── index.html   # 前端頁面
├── docker-compose.yml   # 容器編排文件
├── .gitignore
└── RUNBOOK.md           # 本運維手冊
```

---

## 日常運維操作

### 啟動服務

```bash
cd /home/jeromefromcn/library-system
sudo docker compose up -d
```

首次啟動會自動構建鏡像，可能需要 1-2 分鐘。

### 停止服務

```bash
sudo docker compose down
```

> ⚠️ 數據保存在 Docker Volume `library-system_db_data` 中，停止服務不會丟失數據。

### 重啟服務

```bash
sudo docker compose restart
```

### 查看服務狀態

```bash
sudo docker compose ps
```

正常狀態下應看到兩個容器 `library_app` 和 `library_db` 均為 `running`。

---

## 日誌查看

### 查看全部日誌

```bash
sudo docker compose logs
```

### 實時查看應用日誌

```bash
sudo docker compose logs -f app
```

### 查看數據庫日誌

```bash
sudo docker compose logs -f db
```

---

## 更新部署

當代碼有更新時（從 GitHub 拉取後）：

```bash
cd /home/jeromefromcn/library-system
git pull
sudo docker compose build app
sudo docker compose up -d
```

---

## 數據庫操作

### 進入數據庫

```bash
sudo docker exec -it library_db psql -U library -d librarydb
```

常用 SQL：

```sql
-- 查看所有書籍
SELECT * FROM books;

-- 查看借閱記錄
SELECT r.*, b.title FROM borrow_records r JOIN books b ON r.book_id = b.id;

-- 退出
\q
```

### 數據備份

```bash
sudo docker exec library_db pg_dump -U library librarydb > backup_$(date +%Y%m%d).sql
```

### 數據恢復

```bash
cat backup_20260101.sql | sudo docker exec -i library_db psql -U library -d librarydb
```

---

## API 接口說明

| 方法 | 路徑 | 說明 |
|------|------|------|
| GET | /api/books | 查詢所有書籍 |
| POST | /api/books | 添加書籍 |
| DELETE | /api/books/{id} | 刪除書籍 |
| POST | /api/borrow | 借書 |
| POST | /api/return/{record_id} | 還書 |
| GET | /api/borrows | 查看借閱記錄（?active_only=true 只看未還） |

API 文檔（Swagger）：`http://服務器IP:8080/docs`

---

## 常見問題排查

### 服務無法訪問

1. 確認容器正在運行：`sudo docker compose ps`
2. 確認端口開放：`sudo ss -tlnp | grep 8080`
3. 查看應用日誌：`sudo docker compose logs app`

### 數據庫連接失敗

1. 確認 db 容器健康：`sudo docker inspect library_db | grep -A5 Health`
2. 重啟服務：`sudo docker compose restart`

### 修改數據庫密碼

1. 修改 `docker-compose.yml` 中 `POSTGRES_PASSWORD` 和 `DATABASE_URL`
2. 刪除舊 volume 並重建：
   ```bash
   sudo docker compose down -v
   sudo docker compose up -d
   ```
   ⚠️ 此操作會清空所有數據，需先備份。

---

## 服務器防火牆

如需開放外部訪問 8080 端口：

```bash
sudo ufw allow 8080
```

---

## 架構圖

```
外部請求 :8080
      │
   [Docker: library_app]
   FastAPI + 靜態前端
      │ 內部網絡 library_net
   [Docker: library_db]
   PostgreSQL 數據庫
      │
   [Docker Volume: db_data]
   持久化數據存儲
```
