# 전자칠판 QR 파일 수신기 (EasyUpload / E-Board File Receiver)

윈도우 전자칠판 및 PC용 백그라운드 파일 수신 프로그램입니다.

## 주요 기능
- **PC 부팅 시 자동 시작**: 트레이 아이콘으로 상시 대기
- **어디서나 QR 업로드**: Cloudflare Tunnel을 통한 외부망 접속 지원
- **여러 파일 선택**: 파일 한 개를 고르면 저장할 이름을 바꿀 수 있습니다.
- **한글 파일명과 동시 업로드**: 같은 이름의 파일은 번호를 붙여 각각 저장합니다.
- **간편 설치**: C 드라이브 자동 설치 및 원클릭 셋업

## 다운로드
[GitHub Releases](https://github.com/JunHyuk1203/easyupload/releases)에서 `EBoardReceiver_Setup.exe`를 다운로드하여 실행하세요.

설치 후 Windows 트레이 메뉴에서 **저장 폴더 → QR 보기**를 선택하세요. 기본 저장 폴더는 `다운로드\전자칠판 수신`이며 트레이 메뉴에서 변경할 수 있습니다. 설치 파일에 Python과 Cloudflare 실행 파일이 포함됩니다.

외부 전송에는 Cloudflare Quick Tunnel에 연결할 수 있는 네트워크가 필요합니다. DNS에서 `api.trycloudflare.com`과 발급된 `*.trycloudflare.com` 주소를 조회할 수 있어야 하고, Cloudflare 연결에는 아웃바운드 TCP 또는 UDP 7844 포트가 사용됩니다.

QR 발급 중 HTTP 429가 발생하면 앱이 간격을 두고 두 번 더 시도합니다. 공개 주소에서 수신 서버에 접속할 수 있음을 확인한 뒤 QR이 표시됩니다.

## Windows 설치 파일 빌드

프로젝트 폴더의 Windows Python 환경에서 아래 명령을 순서대로 실행하면 `dist\EBoardReceiver_Setup.exe`가 생성됩니다.

```powershell
python -m pip install -r requirements.txt
python -m PyInstaller --noconfirm --clean eboard-receiver.spec
python -m PyInstaller --noconfirm --clean EBoardReceiver_Setup.spec
```
