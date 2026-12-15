# Blend Save Presets

최대 5개의 Blender 파일 저장 프리셋을 설정하고, 원하는 프리셋의 버튼을 눌러 현재
파일의 복사본을 저장하는 Blender 애드온입니다.

## 지원 버전

- Blender 4.2 이상
- Blender 5.2 LTS, 5.3 검증 완료

## 주요 기능

- 최대 5개의 독립적인 저장 프리셋
- 프리셋별 Blend 저장 폴더 및 파일명 설정
- 프리셋별 Render Output 경로 선택 적용
- 프리셋별 씬 프레임 범위(Start/End) 선택 적용
- 우클릭으로 추가한 프로퍼티를 Input마다 다른 값으로 저장 (Saved Properties)
- 현재 열린 원본 파일의 위치를 변경하지 않는 복사본 저장
- Output Properties에서 설정 및 저장
- 3D Viewport N 패널에서 저장 버튼에 빠르게 접근
- Blender 파일과 분리된 애드온 환경설정으로 프리셋 관리

## 설치

1. [Releases](../../releases)에서 최신 `blend_save_presets-*.zip` 파일을 받습니다.
2. Blender에서 `Edit > Preferences > Get Extensions`를 엽니다.
3. 우측 상단 메뉴에서 `Install from Disk`를 선택합니다.
4. 받은 ZIP 파일을 선택하고 애드온을 활성화합니다.

## 사용 방법

1. `Properties > Output > Blend Save Presets`를 엽니다.
2. 사용할 Input에 `Blend Folder`와 `File Name`을 입력합니다.
3. 복사본에 별도 출력 경로를 저장하려면 `Apply Render Output`을 켜고
   `Render Output`을 입력합니다.
4. 복사본에 다른 프레임 범위를 저장하려면 `Apply Frame Range`를 켜고 `Start`/`End`를
   입력합니다. 스포이트 버튼은 현재 씬의 프레임 범위를 그대로 가져옵니다.
   끄면 현재 씬의 프레임 범위를 그대로 따라갑니다.
5. 해당 Input 아래의 `Save Input N` 버튼을 누릅니다.

빠른 저장 버튼은 `3D Viewport > N 패널 > Blend Save` 탭에서도 사용할 수 있습니다.
N 패널에는 Input 1~5의 저장 버튼만 표시됩니다.

## 저장 동작

- 각 버튼은 해당 Input 한 건만 처리합니다.
- `.blend` 확장자를 생략하면 자동으로 추가합니다.
- 대상 폴더가 없으면 자동으로 생성합니다.
- 같은 경로에 같은 파일명이 있으면 기존 파일을 덮어씁니다.
- 현재 열린 원본 파일의 경로는 변경하지 않습니다.
- 현재 씬의 Render Output은 저장 후 기존 값으로 복구됩니다.
- `Apply Render Output`을 활성화한 경우에만 복사본에 지정 경로가 저장됩니다.
- `Apply Frame Range`를 활성화한 경우에만 복사본에 지정 프레임 범위가 저장되며,
  현재 씬의 프레임 범위는 저장 후 기존 값으로 복구됩니다. End가 Start보다 작으면
  저장하지 않고 오류를 표시합니다.

## Saved Properties (프로퍼티 오버라이드)

원하는 프로퍼티를 Input마다 다른 값으로 복사본에 저장할 수 있습니다.

1. 아무 프로퍼티(오브젝트, 모디파이어, 씬, 머티리얼 노드 소켓, 커스텀 프로퍼티 등)에서
   우클릭 > `Add to Blend Save Presets`를 선택합니다.
2. 해당 프로퍼티가 Input 1~5 모두에 추가되며, 초기값은 추가할 때의 현재 값입니다.
3. 각 Input의 `Properties` 항목에서 값을 수정합니다.
   - 왼쪽 체크박스를 끄면 그 Input에서는 적용하지 않습니다.
   - 스포이트 버튼은 현재 씬의 값을 해당 Input에 다시 담습니다.
4. `Save Input N`을 누르면 지정한 값이 적용된 상태로 복사본이 저장되고, 현재 파일의
   값은 저장 직후 원래대로 복구됩니다.

`Saved Properties` 상자에서 항목별 삭제(X)와 `Clear All`(전체 초기화)을 할 수 있습니다.

참고 사항:

- 프로퍼티는 데이터 블록 이름과 경로로 기억합니다. 다른 파일에서 같은 이름의 대상이
  없거나 이름이 바뀌면 그 항목은 건너뛰고 경고만 표시하며, 저장은 계속됩니다.
- 지원 타입: Bool, Int, Float, 각도, 문자열, Enum, 배열(최대 32), 색상.
  오브젝트 참조 같은 포인터, 다중 선택 Enum, 행렬, 링크된 데이터는 지원하지 않습니다.
- 키프레임이나 드라이버가 걸린 프로퍼티는 추가 시 경고가 표시됩니다. 복사본을 열면
  애니메이션 값이 저장된 값을 덮어씁니다.

## 설정값 관리

Input 1~5의 설정값과 Saved Properties는 개별 `.blend` 파일이 아니라 Blender의 애드온 환경설정에
저장됩니다. 따라서 다른 Blender 파일을 열어도 같은 프리셋을 사용할 수 있습니다.

Blender의 `Auto-Save Preferences`가 비활성화되어 있다면 설정 후
`Preferences > Save Preferences`를 실행해야 다음 실행에서도 설정이 유지됩니다.

## 개발 검증

```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" `
  --background --factory-startup `
  --python ".\smoke_test.py"
```

스모크 테스트는 두 개의 단일 저장 호출, 복사본 생성, 현재 파일 경로 유지, Render
Output·프레임 범위 복구, 프로퍼티 오버라이드의 적용·복구·건너뛰기 및 저장된 복사본의 값을 확인합니다.

## 라이선스

GPL-3.0-or-later
