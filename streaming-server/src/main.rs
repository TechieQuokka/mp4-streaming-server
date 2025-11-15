mod protocol;

use bytes::BytesMut;
use protocol::Message;
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;
use tokio::fs::File;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use tokio::time::sleep;
use tracing::{debug, error, info, warn};

/// 서버 설정
#[derive(Clone)]
struct ServerConfig {
    data_dir: PathBuf,
    chunk_size: usize,
    throttle_mbps: f64, // 전송 속도 제한 (Mbps)
}

impl ServerConfig {
    fn new() -> Self {
        // 프로젝트 루트에서 상대 경로로 data 디렉토리 찾기 (크로스 플랫폼)
        let data_dir = PathBuf::from("../data");

        Self {
            data_dir,
            chunk_size: 64 * 1024, // 64KB
            throttle_mbps: 150.0,   // 150 Mbps (UHD 4K 스트리밍에 적합)
        }
    }

    /// Throttling을 위한 청크당 지연 시간 계산
    fn chunk_delay(&self) -> Duration {
        // Mbps를 바이트/초로 변환
        let bytes_per_second = (self.throttle_mbps * 1_000_000.0) / 8.0;
        let seconds_per_chunk = self.chunk_size as f64 / bytes_per_second;
        Duration::from_secs_f64(seconds_per_chunk)
    }
}

#[tokio::main]
async fn main() -> std::io::Result<()> {
    // 로깅 초기화
    tracing_subscriber::fmt()
        .with_target(false)
        .with_thread_ids(true)
        .init();

    let config = Arc::new(ServerConfig::new());
    let addr = "127.0.0.1:8080";
    let listener = TcpListener::bind(addr).await?;

    info!("🚀 스트리밍 서버 시작: {}", addr);
    info!("📁 데이터 디렉토리: {:?}", config.data_dir.canonicalize().unwrap_or(config.data_dir.clone()));
    info!("⚡ 청크 크기: {} KB", config.chunk_size / 1024);
    info!("🔧 전송 속도 제한: {} Mbps", config.throttle_mbps);

    loop {
        match listener.accept().await {
            Ok((stream, addr)) => {
                let config = Arc::clone(&config);
                info!("✅ 새 클라이언트 연결: {}", addr);

                // 각 클라이언트를 별도 태스크로 처리
                tokio::spawn(async move {
                    if let Err(e) = handle_client(stream, config).await {
                        error!("❌ 클라이언트 처리 오류 {}: {}", addr, e);
                    } else {
                        info!("👋 클라이언트 연결 종료: {}", addr);
                    }
                });
            }
            Err(e) => {
                error!("연결 수락 오류: {}", e);
            }
        }
    }
}

/// 클라이언트 핸들러
async fn handle_client(mut stream: TcpStream, config: Arc<ServerConfig>) -> std::io::Result<()> {
    let mut buffer = BytesMut::with_capacity(4096);
    let mut read_buf = vec![0u8; 4096];

    loop {
        // 데이터 수신
        let n = stream.read(&mut read_buf).await?;
        if n == 0 {
            debug!("클라이언트 연결 종료");
            break;
        }

        buffer.extend_from_slice(&read_buf[..n]);

        // 메시지 파싱
        while let Some(message) = Message::decode(&mut buffer)? {
            debug!("수신 메시지: {:?}", message);

            match message {
                Message::List => {
                    handle_list(&mut stream, &config).await?;
                }
                Message::Request { filename } => {
                    handle_request(&mut stream, &config, &filename, None).await?;
                }
                Message::RangeRequest { filename, start, end } => {
                    handle_request(&mut stream, &config, &filename, Some((start, end))).await?;
                }
                _ => {
                    warn!("예상하지 못한 메시지 타입: {:?}", message);
                }
            }
        }
    }

    Ok(())
}

/// LIST 요청 처리 - 파일 목록 반환
async fn handle_list(stream: &mut TcpStream, config: &ServerConfig) -> std::io::Result<()> {
    info!("📋 파일 목록 요청 처리");

    let mut files = Vec::new();

    // data 디렉토리 읽기 (크로스 플랫폼)
    let mut entries = tokio::fs::read_dir(&config.data_dir).await?;

    while let Some(entry) = entries.next_entry().await? {
        let path = entry.path();
        if path.is_file() {
            if let Some(ext) = path.extension() {
                if ext == "mp4" {
                    if let Some(filename) = path.file_name() {
                        files.push(filename.to_string_lossy().to_string());
                    }
                }
            }
        }
    }

    files.sort();
    info!("발견된 파일: {:?}", files);

    let response = Message::ListResponse { files };
    stream.write_all(&response.encode()).await?;

    Ok(())
}

/// REQUEST / RANGE_REQUEST 처리 - 파일 스트리밍
async fn handle_request(
    stream: &mut TcpStream,
    config: &ServerConfig,
    filename: &str,
    range: Option<(u64, u64)>,
) -> std::io::Result<()> {
    // 파일 경로 생성 (크로스 플랫폼)
    let file_path = config.data_dir.join(filename);

    // 보안: 경로 탐색 공격 방지
    let canonical_data_dir = config.data_dir.canonicalize()?;
    let canonical_file_path = match file_path.canonicalize() {
        Ok(p) => p,
        Err(_) => {
            let error_msg = format!("파일을 찾을 수 없음: {}", filename);
            error!("{}", error_msg);
            let error_response = Message::Error { message: error_msg };
            stream.write_all(&error_response.encode()).await?;
            return Ok(());
        }
    };

    if !canonical_file_path.starts_with(&canonical_data_dir) {
        let error_msg = "잘못된 파일 경로".to_string();
        error!("{}", error_msg);
        let error_response = Message::Error { message: error_msg };
        stream.write_all(&error_response.encode()).await?;
        return Ok(());
    }

    let mut file = match File::open(&canonical_file_path).await {
        Ok(f) => f,
        Err(e) => {
            let error_msg = format!("파일 열기 실패: {}", e);
            error!("{}", error_msg);
            let error_response = Message::Error { message: error_msg };
            stream.write_all(&error_response.encode()).await?;
            return Ok(());
        }
    };

    let file_size = file.metadata().await?.len();

    // Range 요청 처리
    let (start, end) = match range {
        Some((s, e)) => {
            info!("📹 Range Request: {} ({}~{} / {} bytes)", filename, s, e, file_size);
            (s, e.min(file_size))
        }
        None => {
            info!("📹 전체 파일 요청: {} ({} bytes)", filename, file_size);
            (0, file_size)
        }
    };

    // 시작 위치로 이동
    if start > 0 {
        use tokio::io::AsyncSeekExt;
        file.seek(std::io::SeekFrom::Start(start)).await?;
    }

    let total_bytes = end - start;
    let mut sent_bytes = 0u64;
    let delay = config.chunk_delay();

    info!("⏱️  청크당 지연: {:?}", delay);

    // 청크 단위로 전송
    let mut chunk_buffer = vec![0u8; config.chunk_size];

    while sent_bytes < total_bytes {
        let to_read = ((total_bytes - sent_bytes) as usize).min(config.chunk_size);
        let n = file.read(&mut chunk_buffer[..to_read]).await?;

        if n == 0 {
            break;
        }

        let data_msg = Message::Data {
            chunk: chunk_buffer[..n].to_vec(),
        };
        stream.write_all(&data_msg.encode()).await?;

        sent_bytes += n as u64;
        debug!("전송 진행: {}/{} bytes ({:.1}%)", sent_bytes, total_bytes, (sent_bytes as f64 / total_bytes as f64) * 100.0);

        // Throttling: 전송 속도 제어
        sleep(delay).await;
    }

    // EOF 전송
    let eof_msg = Message::Eof;
    stream.write_all(&eof_msg.encode()).await?;

    info!("✅ 전송 완료: {} ({} bytes)", filename, sent_bytes);

    Ok(())
}
