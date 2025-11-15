# 빠른 시작 가이드

## 1단계: 서버 실행

```bash
cd streaming-server
cargo run --release
```

**출력:**
```
🚀 스트리밍 서버 시작: 127.0.0.1:8080
📁 데이터 디렉토리: "...\streaming\data"
⚡ 청크 크기: 64 KB
🔧 전송 속도 제한: 10 Mbps
```

서버를 백그라운드로 실행하려면 별도의 터미널에서 실행하세요.

## 2단계: 클라이언트 설정

새 터미널을 열고:

```bash
cd streaming-client

# Python 의존성 설치 (처음만)
pip install -r requirements.txt
```

## 3단계: 간단한 연결 테스트

```bash
python test_connection.py
```

**예상 출력:**
```
서버 연결 시도...
[OK] 서버 연결 성공: 127.0.0.1:8080
파일 목록 요청...
[INFO] 파일 목록 요청 중...
[OK] 파일 목록 수신: 6개

=== 수신된 파일 목록 (6개) ===
1. 1390942-uhd_4096_2160_24fps.mp4
2. 1409899-uhd_3840_2160_25fps.mp4
...

테스트 성공!
```

## 4단계: 파일 목록 확인 (선택사항)

```bash
python client.py
```

서버에 있는 비디오 파일 목록을 확인할 수 있습니다.

## 5단계: 비디오 재생

```bash
python video_player.py
```

**개선된 CLI 화면:**
```
================================================================================
  사용 가능한 비디오 목록
================================================================================
Index    파일명                                           해상도             FPS
--------------------------------------------------------------------------------
1        1390942-uhd_4096_2160_24fps.mp4               4096x2160       24fps
2        1409899-uhd_3840_2160_25fps.mp4               3840x2160       25fps
3        1717998-uhd_3840_2160_25fps.mp4               3840x2160       25fps
4        2079217-uhd_3840_2160_30fps.mp4               3840x2160       30fps
5        2836305-uhd_3840_2160_24fps.mp4               3840x2160       24fps
6        5956783-uhd_3840_2160_30fps.mp4               3840x2160       30fps
================================================================================

재생할 비디오를 선택하세요.
종료하려면 'q'를 입력하세요.

선택 (인덱스 번호):
```

**사용 방법:**
1. 인덱스 번호로 재생할 파일 선택 (예: `1`)
2. 재생 모드 선택:
   - **1번 (권장)**: 전체 다운로드 후 재생 - 안정적
   - **2번**: 실시간 스트리밍 재생 - 실험적
   - **0번**: 취소하고 다른 파일 선택

**재생 중 조작:**
- `q`: 종료
- `스페이스바`: 일시정지/재개

## 문제 해결

### 서버 연결 실패
- 서버가 실행 중인지 확인
- 방화벽 설정 확인
- 포트 8080이 사용 중인지 확인

### Python 의존성 오류
```bash
# OpenCV 재설치
pip uninstall opencv-python
pip install opencv-python
```

### 비디오 재생 안 됨
- OpenCV가 코덱을 지원하는지 확인
- 다운로드된 파일이 손상되지 않았는지 확인

## 고급 사용법

### 서버 설정 변경

`streaming-server/src/main.rs`의 `ServerConfig`:

```rust
ServerConfig {
    data_dir: PathBuf::from("../data"),  // 비디오 디렉토리
    chunk_size: 64 * 1024,                // 청크 크기 (바이트)
    throttle_mbps: 10.0,                  // 전송 속도 (Mbps)
}
```

### Range Request 테스트

Python에서:

```python
import asyncio
from client import StreamingClient

async def test_range():
    client = StreamingClient()
    await client.connect()

    # 파일의 처음 1MB만 다운로드
    buffer = await client.download_range("video.mp4", 0, 1024*1024)

    await client.disconnect()

asyncio.run(test_range())
```

## 다음 단계

- 다중 클라이언트 동시 연결 테스트
- 네트워크 지연 시뮬레이션
- 전송 속도 제어 효과 확인
- 커스텀 프로토콜 확장

자세한 내용은 [README.md](README.md)를 참조하세요.
