"""
실시간 비디오 스트리밍 플레이어 (VLC 기반)
"""

import asyncio
import vlc
import threading
import time
import os
from io import BytesIO
from client import StreamingClient


class VideoStreamPlayer:
    """
    실시간 비디오 스트리밍 플레이어 (VLC 하드웨어 가속)
    """

    def __init__(self, buffer_size_mb=32):
        self.buffer = BytesIO()
        self.playing = False
        self.total_received = 0
        self.buffer_size_mb = buffer_size_mb
        self.min_buffer_size = buffer_size_mb * 1024 * 1024

        # 동기화 이벤트
        self.streaming_complete = threading.Event()
        self.playback_complete = threading.Event()
        self.buffer_ready = threading.Event()

        self.error = None

        # 실시간 파일 쓰기를 위한 변수
        self.temp_file = None
        self.file_lock = threading.Lock()

    def add_chunk(self, chunk: bytes):
        """청크 추가 (스트리밍 콜백)"""
        if chunk is None:  # EOF
            self.streaming_complete.set()
            self.buffer_ready.set()
            # 파일 닫기
            with self.file_lock:
                if self.temp_file:
                    self.temp_file.close()
                    self.temp_file = None
            print(f"\n[OK] 스트리밍 완료: {self.total_received / 1024 / 1024:.2f} MB")
        else:
            self.buffer.write(chunk)
            self.total_received += len(chunk)

            # 실시간으로 파일에 쓰기
            with self.file_lock:
                if self.temp_file:
                    self.temp_file.write(chunk)
                    self.temp_file.flush()  # 즉시 디스크에 쓰기

            if not self.buffer_ready.is_set() and self.total_received >= self.min_buffer_size:
                self.buffer_ready.set()

    def play_stream(self):
        """스트리밍 재생 (VLC)"""
        temp_filename = "temp_stream.mp4"
        instance = None
        player = None

        try:
            print(f"[INFO] 초기 버퍼링 중... (최소 {self.buffer_size_mb}MB)")

            # 버퍼링 대기
            start_time = time.time()
            while not self.buffer_ready.is_set():
                if time.time() - start_time > 60:
                    print(f"\n[ERROR] 버퍼링 타임아웃")
                    self.error = "버퍼링 타임아웃"
                    return

                time.sleep(0.5)
                mb = self.total_received / 1024 / 1024
                print(f"  버퍼: {mb:.2f} MB / {self.buffer_size_mb} MB", end='\r')

            print(f"\n[OK] 버퍼링 완료: {self.total_received / 1024 / 1024:.2f} MB")
            print("[INFO] 비디오 재생 시작...")

            # 임시 파일 생성 및 초기 버퍼 쓰기
            self.buffer.seek(0)
            with self.file_lock:
                self.temp_file = open(temp_filename, 'wb')
                self.temp_file.write(self.buffer.read())
                self.temp_file.flush()

            # VLC 인스턴스 생성 (하드웨어 가속 활성화)
            vlc_args = [
                '--no-xlib',
                '--video-on-top',
                '--no-video-title-show',
                '--avcodec-hw=any',  # 하드웨어 디코딩
                '--file-caching=3000',  # 3초 캐싱 (스트리밍용)
                '--network-caching=3000',  # 네트워크 캐싱
            ]
            instance = vlc.Instance(' '.join(vlc_args))
            player = instance.media_player_new()

            # 미디어 로드
            media = instance.media_new(os.path.abspath(temp_filename))
            player.set_media(media)

            print("[INFO] VLC 플레이어 시작 (GPU 하드웨어 가속)")
            print("[조작법] 스페이스바: 일시정지/재개, ESC/Q: 종료")

            # 재생 시작
            player.play()
            self.playing = True

            # 재생 시작 대기
            time.sleep(1)

            start_time = time.time()

            # 재생 중
            while self.playing:
                state = player.get_state()

                if state == vlc.State.Ended:
                    print("\n[OK] 재생 완료")
                    break
                elif state == vlc.State.Error:
                    print("\n[ERROR] 재생 오류")
                    self.error = "재생 오류"
                    break
                elif state == vlc.State.Stopped:
                    print("\n[INFO] 재생 중단됨")
                    break

                time.sleep(0.1)

            elapsed = time.time() - start_time
            print(f"[INFO] 재생 시간: {elapsed:.2f}초")

        except Exception as e:
            print(f"[ERROR] 재생 중 오류: {e}")
            self.error = str(e)
            import traceback
            traceback.print_exc()

        finally:
            self.playing = False

            # 파일 닫기
            with self.file_lock:
                if self.temp_file:
                    try:
                        self.temp_file.close()
                        self.temp_file = None
                    except:
                        pass

            # VLC 정리
            if player is not None:
                player.stop()
                time.sleep(0.5)

            # 임시 파일 삭제
            try:
                if os.path.exists(temp_filename):
                    os.remove(temp_filename)
            except Exception as e:
                print(f"[WARN] 임시 파일 삭제 실패: {e}")

            print("[INFO] 비디오 재생이 종료되었습니다.")
            self.playback_complete.set()


async def stream_task(client, filename, player):
    """스트리밍 태스크"""
    try:
        await client.stream_to_callback(filename, player.add_chunk)
    except Exception as e:
        print(f"[ERROR] 스트리밍 오류: {e}")
        player.error = str(e)
        player.streaming_complete.set()


async def play_video(filename: str, host: str = '127.0.0.1', port: int = 8080):
    """비디오 스트리밍 및 재생"""
    client = StreamingClient(host, port)
    player = VideoStreamPlayer(buffer_size_mb=12)  # 12MB 버퍼
    play_thread = None
    stream_task_obj = None

    try:
        await client.connect()

        # 재생 스레드 시작
        play_thread = threading.Thread(target=player.play_stream, daemon=False)
        play_thread.start()

        # 스트리밍 태스크 시작
        stream_task_obj = asyncio.create_task(stream_task(client, filename, player))

        # 재생 완료 대기
        print("[INFO] 재생 진행 중...")

        wait_start = time.time()
        while not player.playback_complete.is_set():
            await asyncio.sleep(0.5)

            # 타임아웃 (10분)
            if time.time() - wait_start > 600:
                print("[WARN] 재생 타임아웃")
                player.playing = False
                break

        print("[INFO] 재생 완료 감지됨")

        # 스트리밍 태스크 취소
        if stream_task_obj and not stream_task_obj.done():
            stream_task_obj.cancel()
            try:
                await stream_task_obj
            except asyncio.CancelledError:
                pass

        # 재생 스레드 종료 대기
        play_thread.join(timeout=5)
        if play_thread.is_alive():
            print("[WARN] 재생 스레드가 아직 실행 중")

        if player.error:
            print(f"[ERROR] 재생 중 에러: {player.error}")

    except Exception as e:
        print(f"[ERROR] 오류 발생: {e}")
        import traceback
        traceback.print_exc()

    finally:
        print("[INFO] 정리 작업 시작...")
        player.playing = False

        # 스트리밍 태스크 정리
        if stream_task_obj and not stream_task_obj.done():
            stream_task_obj.cancel()
            try:
                await stream_task_obj
            except asyncio.CancelledError:
                pass

        await client.disconnect()
        print("[INFO] 스트리밍 세션 종료")


def parse_video_info(filename):
    """파일명에서 비디오 정보 파싱"""
    try:
        name = filename.replace('.mp4', '')
        parts = name.split('_')

        resolution = "Unknown"
        fps = "Unknown"

        for i, part in enumerate(parts):
            if 'uhd' in part.lower() or 'hd' in part.lower() or 'fhd' in part.lower():
                if i + 2 < len(parts):
                    width = parts[i + 1]
                    height = parts[i + 2]
                    if width.isdigit() and height.isdigit():
                        resolution = f"{width}x{height}"
            if 'fps' in part.lower():
                fps_num = part.replace('fps', '').replace('FPS', '')
                if fps_num.isdigit():
                    fps = f"{fps_num}fps"

        return resolution, fps
    except:
        return "Unknown", "Unknown"


def display_video_list(files):
    """비디오 목록을 테이블 형태로 표시"""
    print("\n" + "=" * 80)
    print("  사용 가능한 비디오 목록")
    print("=" * 80)
    print(f"{'Index':<8} {'파일명':<45} {'해상도':<15} {'FPS':<10}")
    print("-" * 80)

    for i, filename in enumerate(files, 1):
        resolution, fps = parse_video_info(filename)
        print(f"{i:<8} {filename:<45} {resolution:<15} {fps:<10}")

    print("=" * 80)


async def main():
    """메인 함수"""
    print("\n" + "=" * 80)
    print("  실시간 비디오 스트리밍 플레이어 (VLC)")
    print("=" * 80)
    print("\n[조작법]")
    print("  - VLC 윈도우에서 스페이스바: 일시정지/재개")
    print("  - VLC 윈도우에서 ESC 또는 Q: 재생 종료")
    print("=" * 80)
    print("\n[INFO] 서버에 연결 중...")

    client = StreamingClient()

    try:
        await client.connect()

        while True:
            # 파일 목록 가져오기
            files = await client.list_files()

            if not files:
                print("[ERROR] 사용 가능한 파일이 없습니다.")
                break

            # 파일 목록 표시
            display_video_list(files)

            # 사용자 선택
            print("\n재생할 비디오를 선택하세요.")
            print("종료하려면 'q'를 입력하세요.\n")

            try:
                user_input = input("선택 (인덱스 번호): ").strip()

                if user_input.lower() == 'q':
                    print("[INFO] 종료합니다.")
                    break

                choice = int(user_input)

                if 1 <= choice <= len(files):
                    selected_file = files[choice - 1]
                    print(f"\n[선택됨] {selected_file}")

                    print("\n" + "=" * 80)
                    print("  스트리밍 재생 시작")
                    print("=" * 80)

                    # 현재 연결 종료
                    await client.disconnect()

                    # 스트리밍 재생
                    await play_video(selected_file)

                    # 재연결
                    print("\n[INFO] 서버에 재연결 중...")
                    await client.connect()
                    print("[OK] 재연결 성공\n")

                else:
                    print(f"[ERROR] 1~{len(files)} 사이의 숫자를 입력하세요.\n")

            except ValueError:
                print("[ERROR] 숫자를 입력해주세요.\n")
            except KeyboardInterrupt:
                print("\n\n[INFO] 중단되었습니다.")
                break
            except Exception as e:
                print(f"[ERROR] 재생 중 오류: {e}")
                import traceback
                traceback.print_exc()

                # 재연결 시도
                if not client.connected:
                    try:
                        print("[INFO] 서버에 재연결 시도 중...")
                        await client.connect()
                    except:
                        print("[ERROR] 재연결 실패")
                        break

    except Exception as e:
        print(f"[ERROR] 오류 발생: {e}")
        import traceback
        traceback.print_exc()

    finally:
        if client.connected:
            await client.disconnect()

        print("\n" + "=" * 80)
        print("  프로그램을 종료합니다.")
        print("=" * 80)


if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n[INFO] 사용자에 의해 중단되었습니다.")
    finally:
        print("\n[INFO] 비디오 플레이어가 종료되었습니다.")
