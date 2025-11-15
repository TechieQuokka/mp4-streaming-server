# 🎥 MP4 Streaming Server & Client

Rust로 구현한 TCP 기반 스트리밍 서버와 Python 클라이언트로 구현한 실시간 비디오 플레이어

## 📋 프로젝트 구조

```
streaming/
├── streaming-server/          # Rust TCP 스트리밍 서버
│   ├── src/
│   │   ├── main.rs           # 서버 메인 로직
│   │   └── protocol.rs       # 커스텀 프로토콜 정의
│   └── Cargo.toml
├── streaming-client/          # Python 클라이언트
│   ├── protocol.py           # 프로토콜 파서
│   ├── client.py             # TCP 클라이언트
│   ├── video_player.py       # 비디오 플레이어
│   └── requirements.txt
├── data/                      # 스트리밍할 MP4 파일들
└── README.md
```

## 🏗️ 아키텍처

### 커스텀 TCP 프로토콜

**메시지 형식:**
```
[4바이트 길이][1바이트 타입][페이로드]
```

**메시지 타입:**
- `0x01` LIST - 파일 목록 요청
- `0x02` LIST_RESPONSE - 파일 목록 응답
- `0x03` REQUEST - 파일 전체 요청
- `0x04` RANGE_REQUEST - 파일 부분 요청 (seek 지원)
- `0x05` DATA - 데이터 청크
- `0x06` EOF - 전송 완료
- `0xFF` ERROR - 에러 메시지

### 주요 기능

**서버 (Rust):**
- ✅ Tokio 기반 비동기 TCP 서버
- ✅ 다중 클라이언트 동시 처리
- ✅ 전송 속도 제어 (Throttling) - 실시간 스트리밍 시뮬레이션
- ✅ Range Request 지원 - 비디오 탐색 기능
- ✅ 청크 단위 전송 (64KB)
- ✅ 크로스 플랫폼 (Windows, macOS, Linux)

**클라이언트 (Python):**
- ✅ asyncio 기반 비동기 TCP 클라이언트
- ✅ 메모리 버퍼 실시간 재생
- ✅ OpenCV를 이용한 비디오 디코딩
- ✅ 개선된 CLI 인터페이스
  - 테이블 형태 파일 목록 표시
  - 해상도 및 FPS 정보 자동 파싱
  - 인덱스 기반 파일 선택
- ✅ 두 가지 재생 모드:
  - 전체 다운로드 후 재생 (권장)
  - 실시간 스트리밍 재생
- ✅ 재생 제어 (일시정지, 종료)

## 🚀 설치 및 실행

### 1. Rust 서버

**필수 요구사항:**
- Rust 1.70 이상

**빌드 및 실행:**
```bash
cd streaming-server
cargo build --release
cargo run --release
```

서버는 기본적으로 `127.0.0.1:8080`에서 실행됩니다.

**서버 설정:**
`src/main.rs`의 `ServerConfig`에서 설정 가능:
```rust
ServerConfig {
    data_dir: PathBuf::from("../data"),  // 비디오 파일 디렉토리
    chunk_size: 64 * 1024,                // 청크 크기 (64KB)
    throttle_mbps: 10.0,                  // 전송 속도 (Mbps)
}
```

### 2. Python 클라이언트

**필수 요구사항:**
- Python 3.7 이상

**의존성 설치:**
```bash
cd streaming-client
pip install -r requirements.txt
```

**실행:**

**파일 목록 확인:**
```bash
python client.py
```

**비디오 스트리밍 재생:**
```bash
python video_player.py
```

## 🎮 사용법

### 1. 서버 시작

터미널 1:
```bash
cd streaming-server
cargo run --release
```

출력 예시:
```
🚀 스트리밍 서버 시작: 127.0.0.1:8080
📁 데이터 디렉토리: "C:\\Users\\seung\\Rust\\Laboratory\\tanda\\streaming\\data"
⚡ 청크 크기: 64 KB
🔧 전송 속도 제한: 10 Mbps
```

### 2. 클라이언트 실행

터미널 2:
```bash
cd streaming-client
python video_player.py
```

### 3. 비디오 재생

**개선된 CLI 화면 예시:**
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

선택 (인덱스 번호): 1

[선택됨] 1390942-uhd_4096_2160_24fps.mp4

재생 모드를 선택하세요:
  1. 전체 다운로드 후 재생 (권장, 안정적)
  2. 실시간 스트리밍 재생 (실험적)
  0. 취소

선택 (1/2/0):
```

**사용 방법:**
1. 인덱스 번호로 파일 선택 (1~6)
2. 재생 모드 선택:
   - **1번**: 전체 다운로드 후 재생 - 안정적
   - **2번**: 실시간 스트리밍 재생 - 실험적
   - **0번**: 취소하고 다른 파일 선택

**재생 제어:**
- `q`: 재생 종료
- `스페이스바`: 일시정지/재개

## 🧪 테스트

### 프로토콜 테스트

```bash
# Python 프로토콜 테스트
cd streaming-client
python protocol.py
```

### Rust 단위 테스트

```bash
cd streaming-server
cargo test
```

### 통합 테스트

1. 서버 실행:
```bash
cd streaming-server
cargo run --release
```

2. 별도 터미널에서 파일 목록 확인:
```bash
cd streaming-client
python client.py
```

3. 비디오 재생 테스트:
```bash
python video_player.py
```

## 📊 성능

**테스트 환경:**
- 서버: Rust (Tokio 비동기)
- 네트워크: localhost
- 비디오: 4K UHD (3840x2160, 25-30fps)

**측정 결과:**
- 전송 속도: ~10 Mbps (설정값)
- CPU 사용률: ~5% (서버), ~15% (클라이언트 재생 시)
- 메모리: ~50MB (서버), ~200MB (클라이언트)

## 🛠️ 개발

### 프로토콜 확장

새로운 메시지 타입 추가:

**1. Rust (`protocol.rs`):**
```rust
#[repr(u8)]
pub enum MessageType {
    // ...
    NewType = 0x07,
}
```

**2. Python (`protocol.py`):**
```python
class MessageType(IntEnum):
    # ...
    NEW_TYPE = 0x07
```

### 디버깅

**Rust 서버 로그 레벨 조정:**
```bash
RUST_LOG=debug cargo run
```

**Python 클라이언트 디버그:**
```python
# client.py 또는 video_player.py에 추가
import logging
logging.basicConfig(level=logging.DEBUG)
```

## 🐛 알려진 제한사항

1. **MP4 실시간 스트리밍**: MP4 파일은 moov atom이 파일 끝에 있는 경우 전체 다운로드가 필요합니다.
   - 해결책: `ffmpeg`로 moov atom을 앞으로 이동 (`-movflags faststart`)

2. **네트워크 지연**: 로컬 네트워크 외부에서는 Throttling 설정 조정이 필요할 수 있습니다.

3. **코덱 지원**: OpenCV에서 지원하는 코덱만 재생 가능합니다.

## 📝 라이선스

MIT License

## 👥 기여

이슈 및 Pull Request를 환영합니다!

## 🔗 참고 자료

- [Tokio Documentation](https://tokio.rs/)
- [OpenCV Python](https://docs.opencv.org/4.x/d6/d00/tutorial_py_root.html)
- [MP4 파일 구조](https://developer.apple.com/documentation/quicktime-file-format)
