# 스타워즈 구공화국의 기사들 (KOTOR, Xbox USA Rev 1판) 한글 패치

Star Wars: Knights of the Old Republic(Xbox)의 한글 패치입니다. 배포 묶음(xdelta)은 릴리즈에 있습니다.

- 적용 대상: Star Wars - Knights of the Old Republic (USA) (Rev 1).xiso.iso
- 원본 md5: `9D7EEB597CD86ECEF5C49E10151642E9`

## 방식

- 글: `dialog.tlk`(TLK V3.0) 문자열을 한글로 바꾸고, GUI 파일(gui.bif 안 GFF)에 박힌 직접 글은 tlk 끝에 새 항목을 더해 STRREF 로 잇습니다.
- 글자: 실행 파일의 글자 그리기 15곳에 2바이트 한글 훅을 넣고, 한글 글꼴은 큰 텍스처 하나(fnt_d16x16)로 대사·메뉴가 함께 씁니다.
- 동영상: XMV(WMV2) 6편을 다시 인코딩해 한글 자막을 굽고, 소리는 원본 바이트 그대로 둡니다.

## 폴더

- `data/` — 번역(`kotor_ko_only.tsv`, id·한글)·사람이 고친 줄(`tone_fix.tsv`)·용어(`glossary.tsv`·`spelling.tsv`)·동영상 자막(`movie_ko.tsv`)·글자표(`charmap.tsv`)
- `tools/` — 글꼴(`mkfont.py`)·대사와 GUI(`build_data.py`)·훅(`build_xbe.py`)·동영상(`xmv.py`·`movsub.py`)·디스크(`build_iso.py`)·배포(`make_dist.py`)
- `docs/` — 조사·작업 기록

원본 게임 데이터(디스크·대사 원문·음성·영상)와 글꼴 파일은 들어 있지 않습니다.
