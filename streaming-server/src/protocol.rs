use bytes::{Buf, BufMut, BytesMut};
use std::io;

/// 메시지 타입 정의
#[repr(u8)]
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum MessageType {
    List = 0x01,           // 파일 목록 요청
    ListResponse = 0x02,   // 파일 목록 응답
    Request = 0x03,        // 파일 전체 요청
    RangeRequest = 0x04,   // 파일 부분 요청
    Data = 0x05,           // 데이터 청크
    Eof = 0x06,            // 전송 완료
    ErrorMsg = 0xFF,       // 에러
}

impl TryFrom<u8> for MessageType {
    type Error = io::Error;

    fn try_from(value: u8) -> Result<Self, Self::Error> {
        match value {
            0x01 => Ok(MessageType::List),
            0x02 => Ok(MessageType::ListResponse),
            0x03 => Ok(MessageType::Request),
            0x04 => Ok(MessageType::RangeRequest),
            0x05 => Ok(MessageType::Data),
            0x06 => Ok(MessageType::Eof),
            0xFF => Ok(MessageType::ErrorMsg),
            _ => Err(io::Error::new(
                io::ErrorKind::InvalidData,
                format!("Unknown message type: {}", value),
            )),
        }
    }
}

/// 프로토콜 메시지
#[derive(Debug, Clone)]
pub enum Message {
    List,
    ListResponse { files: Vec<String> },
    Request { filename: String },
    RangeRequest { filename: String, start: u64, end: u64 },
    Data { chunk: Vec<u8> },
    Eof,
    Error { message: String },
}

impl Message {
    /// 메시지를 바이트로 인코딩
    /// 형식: [4바이트 길이][1바이트 타입][페이로드]
    pub fn encode(&self) -> BytesMut {
        let mut buf = BytesMut::new();

        match self {
            Message::List => {
                buf.put_u32(1); // 페이로드 길이 (타입만)
                buf.put_u8(MessageType::List as u8);
            }
            Message::ListResponse { files } => {
                let payload = files.join("\n");
                let payload_bytes = payload.as_bytes();
                buf.put_u32((1 + payload_bytes.len()) as u32);
                buf.put_u8(MessageType::ListResponse as u8);
                buf.put_slice(payload_bytes);
            }
            Message::Request { filename } => {
                let filename_bytes = filename.as_bytes();
                buf.put_u32((1 + filename_bytes.len()) as u32);
                buf.put_u8(MessageType::Request as u8);
                buf.put_slice(filename_bytes);
            }
            Message::RangeRequest { filename, start, end } => {
                let filename_bytes = filename.as_bytes();
                buf.put_u32((1 + filename_bytes.len() + 16) as u32); // 타입 + 파일명 + start(8) + end(8)
                buf.put_u8(MessageType::RangeRequest as u8);
                buf.put_u64(*start);
                buf.put_u64(*end);
                buf.put_slice(filename_bytes);
            }
            Message::Data { chunk } => {
                buf.put_u32((1 + chunk.len()) as u32);
                buf.put_u8(MessageType::Data as u8);
                buf.put_slice(chunk);
            }
            Message::Eof => {
                buf.put_u32(1);
                buf.put_u8(MessageType::Eof as u8);
            }
            Message::Error { message } => {
                let msg_bytes = message.as_bytes();
                buf.put_u32((1 + msg_bytes.len()) as u32);
                buf.put_u8(MessageType::ErrorMsg as u8);
                buf.put_slice(msg_bytes);
            }
        }

        buf
    }

    /// 바이트에서 메시지 디코딩
    pub fn decode(buf: &mut BytesMut) -> io::Result<Option<Self>> {
        // 최소 5바이트 필요 (길이 4바이트 + 타입 1바이트)
        if buf.len() < 5 {
            return Ok(None);
        }

        // 길이 읽기 (peek)
        let mut length_bytes = &buf[..4];
        let length = length_bytes.get_u32() as usize;

        // 전체 메시지가 버퍼에 있는지 확인
        if buf.len() < 4 + length {
            return Ok(None);
        }

        // 이제 실제로 읽기
        buf.advance(4); // 길이 바이트 건너뛰기
        let msg_type = MessageType::try_from(buf.get_u8())?;
        let payload_len = length - 1; // 타입 바이트 제외

        let message = match msg_type {
            MessageType::List => Message::List,
            MessageType::ListResponse => {
                let payload = buf.split_to(payload_len);
                let files_str = String::from_utf8_lossy(&payload);
                let files = files_str.lines().map(|s| s.to_string()).collect();
                Message::ListResponse { files }
            }
            MessageType::Request => {
                let payload = buf.split_to(payload_len);
                let filename = String::from_utf8_lossy(&payload).to_string();
                Message::Request { filename }
            }
            MessageType::RangeRequest => {
                let start = buf.get_u64();
                let end = buf.get_u64();
                let filename_bytes = buf.split_to(payload_len - 16);
                let filename = String::from_utf8_lossy(&filename_bytes).to_string();
                Message::RangeRequest { filename, start, end }
            }
            MessageType::Data => {
                let chunk = buf.split_to(payload_len).to_vec();
                Message::Data { chunk }
            }
            MessageType::Eof => Message::Eof,
            MessageType::ErrorMsg => {
                let payload = buf.split_to(payload_len);
                let message = String::from_utf8_lossy(&payload).to_string();
                Message::Error { message }
            }
        };

        Ok(Some(message))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_encode_decode_list() {
        let msg = Message::List;
        let mut encoded = msg.encode();
        let decoded = Message::decode(&mut encoded).unwrap().unwrap();

        match decoded {
            Message::List => (),
            _ => panic!("Expected List message"),
        }
    }

    #[test]
    fn test_encode_decode_request() {
        let msg = Message::Request {
            filename: "test.mp4".to_string(),
        };
        let mut encoded = msg.encode();
        let decoded = Message::decode(&mut encoded).unwrap().unwrap();

        match decoded {
            Message::Request { filename } => assert_eq!(filename, "test.mp4"),
            _ => panic!("Expected Request message"),
        }
    }

    #[test]
    fn test_encode_decode_range_request() {
        let msg = Message::RangeRequest {
            filename: "video.mp4".to_string(),
            start: 1000,
            end: 2000,
        };
        let mut encoded = msg.encode();
        let decoded = Message::decode(&mut encoded).unwrap().unwrap();

        match decoded {
            Message::RangeRequest { filename, start, end } => {
                assert_eq!(filename, "video.mp4");
                assert_eq!(start, 1000);
                assert_eq!(end, 2000);
            }
            _ => panic!("Expected RangeRequest message"),
        }
    }
}
