import random, json, os, time, threading, hashlib, sqlite3, re, copy as _copy
from collections import Counter, defaultdict, deque
try:
    import vision
    HAS_VISION = True
except Exception:
    HAS_VISION = False
try:
    import audio
    HAS_AUDIO = True
except Exception:
    HAS_AUDIO = False
# 실시간 사진을 인터넷에서 받을지. 네 컴퓨터(인터넷 됨)=True가 기본.
#  아기가 사물을 만날 때 진짜 이미지를 보고 시각 특징을 뽑는다.
#  (인터넷이 막힌 환경에선 자동으로 특징 없음 처리 — 안 죽는다.)
USE_REAL_IMAGE = True
# 실시간 소리를 인터넷에서 받을지(네 컴퓨터=True), 샘플로 검증할지(False).
USE_REAL_SOUND = False
# 번역을 kaikki에서 실시간으로 받을지(네 컴퓨터=True), 샘플로 검증할지(False).
USE_REAL_TRANSLATION = False

# 화면 버튼으로 런타임에 켜고 끄는 설정. (사이트에서 자동 다운로드 ON/OFF)
SETTINGS = {
    'real_image': USE_REAL_IMAGE,
    'real_sound': USE_REAL_SOUND,
    'real_translation': USE_REAL_TRANSLATION,
    # 아기가 사는 세상은 컴퓨터 하나(예전 빛·소리 세상은 2026-12-09에 뺌 — 아기처럼_바꾸기_목록.txt 바)
    # computer 세상의 내용: False = 시뮬레이션(사전으로 만든 페이지, 인터넷 안 씀)
    #                      True  = 진짜 인터넷(위키백과, 사용자 PC에서만)
    'internet': False,
    # 진짜 화면: 켜면 사용자 PC의 실제 화면을 보고(글자 읽기) 마우스·키보드로 쓴다(screen_world.py).
    # 컴퓨터 전체, 막는 것 없음(사용자 선택). 사람이 쓰는 중이면 묻고 10분 대답 없으면 씀. 기본은 꺼짐.
    'screen': False,
    'real_search': True,   # 사람처럼 브라우저로 검색엔진 조사 — 기본 켜짐(네 컴퓨터).
                           # 아이가 찾는 방법 = 사람: 검색창에 치고 → 사이트 열어 읽음.
                           # (⚙설정에서 끌 수 있음. playwright 없으면 자동으로 못 켜짐)
}

# 집의 부모 자리(2026-12-09 사용자가 정함): True면 사용자(사이트에서 말하는 사람), 사용자가 없을 땐 이 PC의
# 올라마(parent.py). False면 코드로 만든 가짜 부모(SimPerson) — 개발·시험·재기에만 쓴다(실제로 쓸 땐 안 씀).
# server.py가 켤 때 True로 바꾼다.
PARENT_SEAT = False

def set_setting(key, value):
    """화면 버튼이 부르는 함수. 설정을 켜고/끄고, 관련 캐시를 비워 새로 받게 한다."""
    if key not in SETTINGS:
        return False
    SETTINGS[key] = bool(value)
    b = _current.get('baby')
    if key in ('internet', 'screen'):
        global _OUT_SWITCH_AT, _OUT_SWITCH_N
        # 스위치를 누른 것도 사용자가 사이트에서 한 일 — 그때부터 10분은 같이 있는 것(다시 짜기 ⑦, 2026-12-14).
        # 누를 때마다 밖 세상은 새로 만든다(화면 '멈춤'은 화면 설정을 다시 켜야 풀림 — screen_world의 멈춤 그대로). 집은 그대로.
        _OUT_SWITCH_AT = time.time() if value else None
        _OUT_SWITCH_N += 1
    if b is not None and key in ('internet', 'screen'):
        b.last_signal = None
    return True

# 밖(다시 짜기 ⑦, 2026-12-14 사용자가 정함): 밖 스위치를 켠 때(사이트에서 누른 것도 사용자가 곁에 있다는 뜻)
_OUT_SWITCH_AT = None
_OUT_SWITCH_N = 0          # 밖 스위치를 누른 횟수(누를 때마다 밖 세상을 새로)

MEMORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "baby_memory.json")
def long_memory_path():
    """평생 기억 장부(SQLite). 저장 파일 옆에 둔다."""
    return os.path.splitext(MEMORY_FILE)[0] + ".experiences.sqlite3"

# ── 나이 환산 (네가 정한 것) ──
#  1틱 = AGI가 인간 "1일"치를 배우는 양.  AGI 1살 = 365틱.
#  현실 1일 = AGI 10살치 성장.
TICKS_PER_YEAR = 365

# 컴퓨터 세상의 단계: 사람 아기처럼 '할 수 있게 된 것'으로, 앞 단계를 건너뛰지 않고 오른다.
# (이정표 이름, 그 이정표를 넘으면 되는 단계 이름, 재는 것, 기준) — 처음 넘은 걸음을 이정표로 적는다.
GROWTH_STAGES = [
    ("말소리에 반응", "말소리에 반응하기", "react", 1),          # 사람 말에 맞게 반응해 좋아함을 처음 들음
    ("말 알아듣기", "말 알아듣기", "frames", 3),                 # 여러 말투를 알아들음(겪어서)
    ("낱말 50개", "낱말이 늘어남", "words", 50),                  # 아기도 50낱말쯤부터 빨리 는다
    ("묻는 말에 답하기", "묻고 답하기", "answers", 3),            # 물으면 맞게 대답
    ("혼자 해내기", "도움 없이 해내기", "alone", 5),              # 귀띔 없이 부탁을 해냄
    ("스스로 찾아 배우기", "궁금해서 스스로 찾기", "self", 3),     # 스스로 정한 걸 찾아냄
    ("묶어 생각하고 확인하기", "묶어 생각하고 확인하기", "think", 1),  # 무리를 짓고 가설이 맞는 걸 확인
]
GROWTH_START = "보고 듣기"


def stage_for_learning(baby):
    """단계를 '나이'가 아니라 겪어서 생긴 것으로 정한다(_growth_stage).
       살수록 자동으로 오르는 게 아니라, 진짜 배워야 다음 단계로."""
    return baby._growth_stage()

# ── 세상 ──
#  아기가 사는 곳은 컴퓨터 하나(computer_world). 예전 빛·소리 신호와 숨은 보상 규칙은 2026-12-09에 뺌.
import computer_world as _computer_world
ACTIONS=list(_computer_world.ACTIONS)   # 몸이 할 수 있는 것 = 컴퓨터 세상의 몸짓
IMAGINE_TOP=3   # 컴퓨터 세상에서 행동 하나당 떠올리는 결과 수
PROSPECT_MASS=0.9   # 컴퓨터 세상: '해 보면 새로울까'를 볼 때 떠올리는 결과(가능성 합이 이만큼 될 때까지)
# (찾던 게 눈앞에 보이면 누르는 건 2026-12-22부터 늘 — 전엔 80% 확률. 눌러 보니 딴 데로 간 것은 빼고. 진행기록 138)
SCRIBBLE_MAX=4   # 마음에 둔 말 없이 글자 치기를 하면 글쇠를 1~이만큼 마구 누른다(끄적이기, 정해 둔 값 — 바꿔도 됨)
# 끈질긴 궁금증(사용자 요청): 못 풀면 잊지 않고 남겼다가, 시간이 지나면 안 해 본 방법으로 다시 해 본다
SELF_GOAL_CURIOSITY=5   # 이만큼 자꾸 마주친 모르는 것은 스스로 '알아낼 것'으로 정한다
REVISIT_GAP=200         # 못 푼 것은 이만큼 지난 뒤 다시 꺼낸다
# (할 일이 없을 때 이것들을 꺼내는 건 2026-12-22부터 심심해지면 — 전엔 걸음마다 확률로. Baby.NO_NEW_AFTER, 진행기록 138)
SELF_PATIENCE=150       # 스스로 정한 목표·다시 해 보기는 이만큼 해 보고 일단 내려놓는다(잊지는 않음)
RECENT_EPISODES=300   # 저장 파일에 같이 두는 최근 경험 수(평생 기억은 장부에 전부)
# 관측 형식 번호. 세상이 바뀌면 번호도 바뀌어 옛 경험과 섞이지 않는다(3 = 예전 빛·소리 세상, 4 = 컴퓨터 세상).
OBS_SCHEMA=4
# 4단계: 옹알이 후보(아직 뜻 없는 소리 조각).
BABBLE=["ba","mu","da","go","ne","pa","ti","lo","wa","ki","bo","na","se","ru","mi"]
# 환경의 사물들: 사물(경험) -> {언어코드: 단어}.
# 모국어는 한국어(ko). 같은 사물에 외국어를 추가로 얹을 수 있다(ko는 유지).
# 하드코딩 정답표가 아니라 "환경이 들려주는 소리"일 뿐 — 들으며 스스로 연결.
OBJECTS={}   # 비움 — 내가 멋대로 박은 단어 제거. 사전(dict_loader)에서 채운다.
# (예전 세상이 두·세 단어 문장을 들려줄 때 쓰던 언어별 어순 규칙은 2026-12-09에 그 세상과 함께 뺌)


class World:
    """사전 담는 곳: 사물(낱말)마다 언어별 이름, 명사·동사·어울리는 짝, 언어.
       (예전 빛·소리 세상의 움직임 — 신호·숨은 보상·문장 들려주기 — 은 2026-12-09에 뺌. 사물 그림·소리는 뺄지 여쭤보는 중)"""
    def __init__(self, seed=7):
        self.rng=random.Random(seed)
        self.objects={o:dict(langs) for o,langs in OBJECTS.items()}  # 사물->{언어:단어}
        self.obj_attr={}  # 사물 -> 속성(의미범주). 단어와 함께 경험하는 신호.
        self.nouns=[]     # 사전에서 온 명사(문장 어순용)
        self.subjects=[]  # (구) 한국어 사람류
        self.subjects_by_lang={}  # 언어 -> 주어 후보 목록
        self.verbs=[]     # 사전에서 온 동사(문장 어순용)
        self.verbs_by_lang={}  # 언어별 동사 목록
        # (연어(어울리는 낱말 짝)와 예전 세상의 사물 그림·소리 칸은 2026-12-15에 뺌 — 할 일 #71. 진행기록 124)
        self.active_langs=["ko"]   # 사전을 넣은 언어(기본 한국어)
    def add_object(self, obj, word, lang="ko"):
        if obj not in self.objects: self.objects[obj]={}
        self.objects[obj][lang]=word
    def enable_lang(self, lang):
        if lang not in self.active_langs: self.active_langs.append(lang)


def load_dictionary_into(world, levels=("초급",), pos=("명사",), limit=200, files=None, lang="ko"):
    """공개 사전에서 단어를 가져와 환경(world)에 채운다(언어별).
       명사: 사물로 추가(그 언어 단어로) + 속성.  동사: 그 언어 어순용 동사 목록에.
       lang="ko": 국립국어원 한국어기초사전.  lang="en": Longman 영어 기초단어.
       내가 고른 단어가 아니라 공개 사전에서 온 진짜 단어."""
    # 언어별 로더 선택
    try:
        if lang == "ko":
            import dict_loader as DL
        elif lang == "en":
            import dict_loader_en as DL
        elif lang == "ja":
            import dict_loader_ja as DL
        else:
            return 0
    except Exception:
        return 0

    # 언어별 동사 목록 보관소 준비
    if not hasattr(world, "verbs_by_lang"):
        world.verbs_by_lang = {}
    world.verbs_by_lang.setdefault(lang, [])

    n = 0
    # 명사 → 사물(그 언어 단어 달기)
    if "명사" in pos:
        try:
            nouns = DL.load_words(levels=levels, pos_filter=("명사",),
                                  limit=limit, files=files, save=False)
        except Exception:
            nouns = []
        for w in nouns:
            name = w["word"]
            if name not in world.objects:
                world.objects[name] = {}
                cat = (w.get("category") or "미상")
                world.obj_attr[name] = cat.split(">")[0].strip()
            world.objects[name][lang] = name   # 그 언어 단어
            if name not in world.nouns:
                world.nouns.append(name)
            # 사람류 명사(친족/사람종류/직업/인간관계)는 주어 후보로
            _cat = (w.get("category") or "")
            _sub = _cat.split(">")[-1].strip()
            if lang == "ko" and _sub in ("친족 관계","사람의 종류","직업","인간관계"):
                if name not in world.subjects:
                    world.subjects.append(name)
                world.subjects_by_lang.setdefault("ko", [])
                if name not in world.subjects_by_lang["ko"]:
                    world.subjects_by_lang["ko"].append(name)
            n += 1
        world.enable_lang(lang)
    # 동사 → 그 언어 어순용 목록
    if "동사" in pos:
        try:
            verbs = DL.load_words(levels=levels, pos_filter=("동사",),
                                  limit=limit, files=files, save=False)
        except Exception:
            verbs = []
        for w in verbs:
            v = w["word"]
            if v not in world.verbs_by_lang[lang]:
                world.verbs_by_lang[lang].append(v)
            if v not in world.verbs:
                world.verbs.append(v)
            # 타동사 여부: 뜻풀이에 '~을/를 ...'이 있으면 목적어를 가진다
            if lang == "ko":
                import re as _re
                d = w.get("definition") or ""
                if not hasattr(world, "transitive"):
                    world.transitive = {}
                world.transitive[v] = bool(_re.search(r'[가-힣]+[을를]\s', d))
            n += 1
    return n


# 받을 언어들. 네 컴퓨터에서 kaikki가 이 언어들의 번역을 준다.
# 'ALL' 로 두면 kaikki가 가진 모든 언어(수백 개)를 다 받는다(진짜 '모든 나라').
TARGET_LANGS = ('ko','ja','zh','fr','es','de','ru','it','pt','ar','hi','vi','th','id')
TRANSLATE_ALL_LANGS = False   # True면 위 목록 무시하고 kaikki의 모든 언어

# 검증용 샘플 번역 (kaikki 막힌 환경에서 연결 로직 확인용 — 여러 나라 언어).
# 진짜는 translate_loader.fetch_translations_real 로 네 컴퓨터에서 받는다.
_SAMPLE_TRANSLATIONS = {
    "apple":  {"ko":"사과","ja":"リンゴ","zh":"苹果","fr":"pomme","es":"manzana","de":"Apfel","ru":"яблоко"},
    "water":  {"ko":"물","ja":"水","zh":"水","fr":"eau","es":"agua","de":"Wasser","ru":"вода"},
    "dog":    {"ko":"개","ja":"犬","zh":"狗","fr":"chien","es":"perro","de":"Hund","ru":"собака"},
    "cat":    {"ko":"고양이","ja":"猫","zh":"猫","fr":"chat","es":"gato","de":"Katze","ru":"кошка"},
    "school": {"ko":"학교","ja":"学校","zh":"学校","fr":"école","es":"escuela","de":"Schule","ru":"школа"},
    "friend": {"ko":"친구","ja":"友達","zh":"朋友","fr":"ami","es":"amigo","de":"Freund","ru":"друг"},
    "book":   {"ko":"책","ja":"本","zh":"书","fr":"livre","es":"libro","de":"Buch","ru":"книга"},
    "tree":   {"ko":"나무","ja":"木","zh":"树","fr":"arbre","es":"árbol","de":"Baum","ru":"дерево"},
    "hand":   {"ko":"손","ja":"手","zh":"手","fr":"main","es":"mano","de":"Hand","ru":"рука"},
    "fire":   {"ko":"불","ja":"火","zh":"火","fr":"feu","es":"fuego","de":"Feuer","ru":"огонь"},
}


# 검증용 샘플 페이지(크롤링 막힌 환경에서 꼬리물기 구조 확인).
# 진짜는 crawler가 위키백과를 긁어온다(네 컴퓨터).
# 컴퓨터 세상(시뮬) 내용: 사전이 없을 때 쓰는 작은 내장 페이지(직접 쓴 짧은 설명).
_BUILTIN_SIM_ENTRIES = [
    {"word": "사과", "definition": "빨갛고 둥근 과일. 나무에서 열린다.", "category": "음식"},
    {"word": "과일", "definition": "나무나 풀에서 열리는 먹을 수 있는 열매.", "category": "음식"},
    {"word": "열매", "definition": "식물이 꽃이 진 뒤에 맺는 것.", "category": "식물"},
    {"word": "나무", "definition": "단단한 줄기가 있고 오래 사는 식물.", "category": "식물"},
    {"word": "식물", "definition": "땅에 뿌리를 내리고 햇빛으로 사는 생물.", "category": "식물"},
    {"word": "생물", "definition": "생명이 있어 자라고 움직이는 것. 동물과 식물이 있다.", "category": "자연"},
    {"word": "동물", "definition": "스스로 움직이고 먹이를 먹는 생물.", "category": "동물"},
    {"word": "개", "definition": "사람과 함께 사는 동물. 냄새를 잘 맡는다.", "category": "동물"},
    {"word": "고양이", "definition": "작고 날쌘 동물. 쥐를 잘 잡는다.", "category": "동물"},
    {"word": "쥐", "definition": "작은 동물. 고양이가 잡는다.", "category": "동물"},
    {"word": "물", "definition": "생물이 살려면 마셔야 하는 맑은 것. 비가 되어 내린다.", "category": "자연"},
    {"word": "비", "definition": "하늘의 구름에서 떨어지는 물.", "category": "자연"},
    {"word": "구름", "definition": "하늘에 떠 있는 작은 물 덩어리.", "category": "자연"},
    {"word": "하늘", "definition": "땅 위로 보이는 넓은 공간. 구름과 해가 있다.", "category": "자연"},
    {"word": "해", "definition": "하늘에서 빛과 열을 주는 것. 식물이 자라게 한다.", "category": "자연"},
    {"word": "빛", "definition": "해나 불에서 나와 눈으로 보게 하는 것.", "category": "자연"},
    {"word": "불", "definition": "뜨겁고 빛을 내며 타는 것.", "category": "자연"},
    {"word": "사람", "definition": "말을 하고 생각하는 동물.", "category": "사람"},
    {"word": "말", "definition": "사람이 생각을 소리나 글로 나타내는 것.", "category": "언어"},
    {"word": "글", "definition": "말을 눈으로 볼 수 있게 적은 것.", "category": "언어"},
    {"word": "책", "definition": "글을 묶어 읽을 수 있게 만든 것.", "category": "물건"},
    {"word": "컴퓨터", "definition": "글과 그림을 보여 주고 계산하는 기계.", "category": "물건"},
    {"word": "기계", "definition": "사람이 일을 쉽게 하려고 만든 물건.", "category": "물건"},
    {"word": "음식", "definition": "사람이나 동물이 먹는 것. 과일도 음식이다.", "category": "음식"},
]
def _weighted_overlap(a, b, sa=None, sb=None):
    """가중 겹침(Σmin, Σmax). 값이 모두 0 이상이므로 Σmax = Σa + Σb − Σmin.
    겹치는 칸만 보면 되어 빠르다(결과는 같은 값, 더하는 순서만 다름)."""
    if len(a) > len(b):
        a, b, sa, sb = b, a, sb, sa
    inter = 0.0
    for k, v in a.items():
        w = b.get(k)
        if w is not None:
            inter += v if v < w else w
    if sa is None:
        sa = sum(a.values())
    if sb is None:
        sb = sum(b.values())
    return inter, sa + sb - inter

_SIM_ENTRIES_CACHE = []
def _config_value(name, default):
    """config.py 값(없거나 못 읽으면 기본값)."""
    try:
        import config
        return getattr(config, name, default)
    except Exception:
        return default


def _sim_entries():
    """시뮬 내용: 사전(국립국어원 한국어기초사전) 뜻풀이. 없으면 내장 페이지."""
    if not _SIM_ENTRIES_CACHE:
        try:
            import computer_world
            got = computer_world.sim_entries_from_dictionary()
        except Exception as e:
            print("컴퓨터 세상: 사전 페이지 못 만듦 → 내장 페이지 사용:", e)
            got = []
        _SIM_ENTRIES_CACHE.extend(got if len(got) >= 10 else _BUILTIN_SIM_ENTRIES)
    return _SIM_ENTRIES_CACHE


_FOREIGN_ENTRIES_CACHE = []
def _foreign_entries(limit_ja=400):
    """집 '사전' 프로그램에 같이 넣는 다른 나라 말 항목(컴퓨터 강점 — 재설계안 3-5, 12-14 사용자 "이어 줘").
       - 번역 잇기(link_translations_into와 같은 곳): 영어 낱말 하나에 여러 나라 말. 뜻풀이 자리에 그 말들을 적는다
         ('사과 · リンゴ · …'). 사전에서 '사과'를 찾으면 'apple'이 같이 나오고, apple을 펴면 '사과'로 이어진다.
       - 일본어 기초사전(dict_loader_ja): 낱말과 영어 뜻. 사전 파일이 없으면(이 PC에서 받기 전·시험) 건너뜀.
       영어 기초사전(Longman)은 뜻풀이가 없어 따로 넣지 않는다(번역이 붙은 영어 낱말만 들어감)."""
    if _FOREIGN_ENTRIES_CACHE:
        return _FOREIGN_ENTRIES_CACHE
    out = []
    w = World()
    try:
        link_translations_into(w, list(_SAMPLE_TRANSLATIONS.keys()))
    except Exception as e:
        print("집 사전: 번역 못 이음:", e)
    for ew, names in w.objects.items():
        others = [names[c] for c in ("ko", "ja") if names.get(c)]
        others += [v for c, v in sorted(names.items()) if c not in ("ko", "ja", "en") and v]
        if others:
            out.append({"word": ew, "definition": " · ".join(others), "category": "영어", "lang": "en"})
    try:
        import dict_loader_ja
        got = dict_loader_ja.load_words(pos_filter=("명사", "동사"), limit=limit_ja)
    except Exception:
        got = []                                  # 일본어 사전 파일이 없음(받기 전·시험) — 건너뜀
    for e in got:
        if e.get("word") and e.get("definition"):
            out.append({"word": e["word"], "definition": e["definition"], "category": "일본어", "lang": "ja"})
    _FOREIGN_ENTRIES_CACHE.extend(out)
    return _FOREIGN_ENTRIES_CACHE


def link_translations_into(world, eng_words, want_langs=None):
    """영어 단어들의 번역을 받아 한 사물에 여러 언어를 단다.
       사과=apple=リンゴ 처럼 한 사물을 여러 언어로 알게 된다.
       진짜 받기(kaikki)는 네 컴퓨터에서. 막힌 환경에선 샘플로 연결 로직만 검증.
       반환: 번역이 붙은 사물 수."""
    if want_langs is None:
        want_langs = None if TRANSLATE_ALL_LANGS else TARGET_LANGS
    real = False
    try:
        if SETTINGS['real_translation']:
            import translate_loader
            real = True
    except Exception:
        real = False
    n = 0
    for ew in eng_words:
        tr = None
        if real:
            try:
                tr = translate_loader.fetch_translations_real(ew, want_langs=want_langs)
            except Exception:
                tr = None
        if not tr:
            tr = _SAMPLE_TRANSLATIONS.get(ew)
        if not tr:
            continue
        # 사물 키는 영어 단어. 거기에 en + 번역 언어들을 단다.
        if ew not in world.objects:
            world.objects[ew] = {}
            world.obj_attr.setdefault(ew, "미상")
        world.objects[ew]["en"] = ew
        if ew not in world.nouns:
            world.nouns.append(ew)
        for code, w in tr.items():
            world.objects[ew][code] = w
            world.enable_lang(code)
        world.enable_lang("en")
        n += 1
    return n


class Baby:
    def __init__(self, mem_len=2):
        import threading as _th
        self.lock = _th.RLock()   # 자동 스레드와 메인이 동시에 안 건드리게
        # 진짜 이해/사회성 상태 미리 준비 (없어서 나는 오류 원천 차단)
        self.isa={}; self.causes={}; self.relations={}; self.doubts={}
        self.concept_web={}; self.metaphors={}; self.grounding={}
        self.partner_said={}; self.talk_topics=[]; self.first_words=[]
        self.indirect_knowledge={}  # 검색/번역/샘플은 직접 관측과 별도로 보관
        # 컴퓨터 세상에서 겪은 것
        self.read_pages={}        # 직접 읽은 페이지 {제목: {text, source, times, first_tick, last_tick}}
        self.heard_answers={}     # 사람에게 물어서 들은 말 {단어: [{text, tick, from, matches_reading}]}
        self.cross_sit_state={}   # 가리킨 것·같이 보는 것 없이 들은 낱말 → {n: 들은 수, with: 매번 같이 있던 것}(진행기록 143)
        self.current_goal={}      # 지금 부탁받은 것 {word, since, from}
        self.goal_history=[]      # 부탁 기록 [{word, since, done, steps, found}]
        self.open_problems={}     # 풀지 못한 것(포기하지 않고 남김) {단어: {from, since, tries, methods, last, why}}
        self.solved_problems=[]   # 푼 것 [{word, how, tries, methods, at}]
        self.concept_state={}     # 묶어서 생각한 무리(concepts.ConceptMemory)
        self.hypothesis_state={}  # 세운 가설과 확인한 것(hypotheses.HypothesisBook)
        self.imitation_state={}   # 사람이 하는 걸 보고 배운 것(person_watch.Imitation)
        self.hand_state={}        # 손: 글쇠마다 눌렀을 때 화면에 나온 글자 {글쇠: {글자: 횟수}} — 눌러 보고 익힌 것
        self.private_state={}     # 혼잣말(⑥): 말투마다 혼잣말로 해낸 수, 소리 내서·속으로 한 수
        self.recall_state={}      # 기억 세기(recall_practice.RecallPractice) — 쓸수록 세지고 흐려지지 않음
        self.sleep_state={}       # 잠: 마지막으로 잔 걸음, 잔 횟수, 잠 기록
        self.surprise_state={}    # 놀란 것: 기록과 다시 해 본 결과
        self.lp_state={}          # 배움이 느는 곳: 곳마다 최근 예측이 틀린 정도(learning_progress.LearningProgress)
        self.frame_shapes={}      # 말투마다 '답이 설명의 얼마만큼이었나'(겪은 것) — 일부만 오면 까닭을 묻는 말투
        self.emotion_state={}     # 마음이 크게 움직인 일과 그때 더 세게 기억한 것
        self.social_state={}      # 사람이 곁에 있던 때, 사람이 말하거나 누른 것(같이 보기)
        self.map_state={}         # 머릿속 지도: 어느 화면에서 무엇을 봤고, 무엇을 누르면 어디로 갔나(겪은 것)
        self.milestone_state={}   # 자라는 단계: 처음 해낸 때(이정표)와 그걸 재는 셈
        self.plan_state={}        # 생각 그릇: 몇 걸음 앞까지 내다보나, 그 깊이의 계획이 잘 맞았나(겪은 것)
        self.chunk_state={}       # 몸에 밴 동작: 여러 번 해낸 행동 순서가 한 덩어리로(겪은 것)
        self.know_state={}        # 아는 느낌: 대답할 거리(어디서 알았나·또렷한가)마다 대답이 맞았던 비율(겪은 것)
        self.run_state={}         # 해 보니 실행되는 것: 파일 이름 끝(.exe·.txt 등)마다 [실행됨, 안 됨]
        self.computer_log=[]      # 화면에 보일 최근 일
        self.computer_env_state={}
        self.language_state={}      # 말 배운 것(조각 나누기·틀·반응 단어)
        self.open_questions={}      # 진짜 사람에게 물었는데 아직 대답 없는 것 {단어: {asked, frame, tick}}
        self.pending_utterance={}   # 방금 들은 말에 대해 해 본 것(반응 기다림)
        self._lang=None
        self._env=None
        self._home_env=None     # 밖에 나가 있는 동안 남겨 둔 집(⑦)
        self.mem_len=mem_len
        self.memory=defaultdict(lambda:defaultdict(int))   # 0단계: 패턴
        self.hist=[]
        self.hits=0; self.chances=0; self.lived=0
        self.world=World()
        self.mood=0.0; self.mood_sum=0.0; self.last_feeling=None
        # (예전 세상의 숨은 보상으로 배우던 칸 — 행동 가치·흔적·보상 합·성장 곡선 —, 예전 채팅의 '그거' 떠올리기 칸,
        #  들은 문장으로 어순 배우던 칸은 2026-12-09에 그 세상과 함께 뺌. 예전 기억 파일의 그 칸은 불러올 때 안 씀)
        self.explored=set()
        self.word_link=defaultdict(lambda: defaultdict(lambda: defaultdict(int)))  # 사물->언어->단어
        self.obj_attr=defaultdict(lambda: defaultdict(int))  # 사물->속성->경험횟수 (의미)
        self.words_known=0       # 연결이 잡힌 경험 수
        self.last_signal=None
        self.last_action=None
        # 최근 경험(작업 기억). 평생 기억은 전부 장부(long_memory)에 남는다.
        self.episodes=deque(maxlen=RECENT_EPISODES)
        self._long=None
        self.action_effects={}
        self.sensory_word_experiences=[]
        self.media_reference_keys = {}
        self.sensory_contexts={}
        self.reported_sensory_contexts={}
        self.teaching_events=[]
        self.unlabeled_observations=[]
        self.pending_sensory_forecast = {}
        self.pending_attention_forecasts = {}
        self.pending_cross_forecast = {}
        self.passive_prediction = {}  # independent sensory sequence models
        self.labeled_observations=[]  # bounded, externally labeled sensory encounters
        self.observed_event_ids=[]  # durable replay ledger independent of bounded observations
        self.observed_event_fingerprints={}  # SHA256 of original sensor report and annotation
        self._event_ledger_path = None  # optional disk-backed ledger; legacy JSON remains compatible
        self.label_corrections=[]  # auditable corrections supported by a separate observation
        self.reobservation_requests={}  # persistent requests; no fake sensor observations

    def _key(self):
        if len(self.hist)<self.mem_len: return None
        return tuple(self.hist[-self.mem_len:])

    def action_effect_prediction(self, action, before):
        """Empirical intervention outcomes, not proof of causality."""
        result = {}
        for field in sorted(before):
            key = str(before[field])
            counts = self.action_effects.get(action, {}).get(field, {}).get(key, {})
            total = sum(counts.values())
            if total:
                top = max(counts.values())
                winners = [v for v, n in counts.items() if n == top]
                result[field] = {"prediction": winners[0] if len(winners) == 1 and total >= 2 else None,
                                 "support": total, "outcomes": dict(counts)}
        return result

    def _learn_action_effect(self, action, before, after):
        for field in sorted(set(before) & set(after)):
            counts = self.action_effects.setdefault(action, {}).setdefault(field, {}).setdefault(str(before[field]), {})
            value = str(after[field])
            counts[value] = counts.get(value, 0) + 1

    def _learn_sensory_context(self, features, *, stream=None):
        """Online co-occurrence learning, isolated by reported sensor stream."""
        contexts = self.sensory_contexts if stream is None else self.reported_sensory_contexts.setdefault(stream, {})
        tokens = sorted(set(features))
        for token in tokens:
            row = contexts.setdefault(token, {})
            for other in tokens:
                if other != token:
                    row[other] = row.get(other, 0) + 1

    def sensory_representation(self, features, *, stream=None, contexts=None):
        """Sparse distributional representation; no catalogue or word labels."""
        frozen = getattr(self, "_frozen_choice", None)
        if frozen is not None and stream is None and contexts is None:
            # Key by iteration order: summation order must match the uncached path.
            key = ("representation", tuple(features))
            if key not in frozen:
                frozen[key] = self._sensory_representation_uncached(features)
            return dict(frozen[key])
        return self._sensory_representation_uncached(features, stream=stream, contexts=contexts)

    def _sensory_representation_uncached(self, features, *, stream=None, contexts=None):
        if contexts is None:
            contexts = self.sensory_contexts if stream is None else self.reported_sensory_contexts.get(stream, {})
        vector = defaultdict(float)
        for token in set(features):
            vector[token] += 1.0
            row = contexts.get(token, {})
            total = sum(row.values())
            if total:
                for other, count in row.items():
                    vector[other] += count / total
        return dict(vector)

    def sensory_similarity(self, left, right, *, stream=None, contexts=None):
        frozen = getattr(self, "_frozen_choice", None)
        if frozen is not None and stream is None and contexts is None:
            # Same inputs in the same iteration order give the same float result.
            key = ("ssim", tuple(left), tuple(right))
            if key not in frozen:
                frozen[key] = self._sensory_similarity_uncached(left, right)
            return frozen[key]
        return self._sensory_similarity_uncached(left, right, stream=stream, contexts=contexts)

    def _sensory_similarity_uncached(self, left, right, *, stream=None, contexts=None):
        a, b = self.sensory_representation(left, stream=stream, contexts=contexts), self.sensory_representation(right, stream=stream, contexts=contexts)
        overlap, total = _weighted_overlap(a, b)
        return overlap / total if total else 0.0

    def _freeze_sensory_forecast(self, forecast, stream):
        # Snapshot only issued forecasts; no future observation can change this basis.
        if forecast.get("alternatives"):
            forecast["issued_contexts"] = {k: dict(v) for k, v in self.reported_sensory_contexts.get(stream, {}).items()}
        return forecast

    def action_forecast_reliability(self, signal=None):
        """Estimate source-specific reliability from past issued forecasts only.

        Each observed action contributes at most one trial per source. A neutral
        Beta(1,1) prior expresses uncertainty, not an experienced outcome.
        Evidence comes from every remembered experience, grouped by context.
        """
        totals = {a: {k: [0.0, 0] for k in ("direct", "transfer")} for a in ACTIONS}
        current = None if signal is None else set(signal)
        borrowed = {a: {k: [0.0, 0.0] for k in ("direct", "transfer")} for a in ACTIONS}
        _, stats = self._ltm()
        for action, g in stats.groups_for(OBS_SCHEMA, totals):
            previous = set(g.before)
            exact = current is None or current == previous
            weight = 1.0 if exact else self.sensory_similarity(current, previous)
            if not weight:
                continue
            target = totals if exact else borrowed
            for kind, pair in target[action].items():
                if g.rel_n[kind]:
                    pair[0] += weight * g.rel_sum[kind]
                    pair[1] += weight * g.rel_n[kind]
        for action, kinds in totals.items():
            for kind, pair in kinds.items():
                hits, trials = borrowed[action][kind]
                scale = 1.0 / ((1.0 + trials) * (1.0 + pair[1]))
                pair[0] += hits * scale
                pair[1] += trials * scale
        return {a: {k: {"matched_mass": v[0], "trials": v[1],
                        "reliability": (1 + v[0]) / (2 + v[1])}
                    for k, v in kinds.items()} for a, kinds in totals.items()}

    def experiential_concept_profiles(self, with_support=False):
        """Provisional functional representations from observed transitions.

        A feature is represented by action-conditioned changes observed alongside
        it. These are associations, not causal or semantic labels. Counts are
        added once per experience and cover every remembered experience.
        """
        _, stats = self._ltm()
        result, support = stats.normalized_profiles(OBS_SCHEMA)
        result = {t: {k: v for k, v in row.items() if k[0] in ACTIONS} for t, row in result.items()}
        return (result, support) if with_support else result

    def experiential_context_similarity(self, left, right, profiles, mix=0.5, support=None, action=None):
        """Combine perceptual association with learned functional evidence."""
        frozen = getattr(self, "_frozen_choice", None)
        if frozen is not None:
            key = ("esim", tuple(left), tuple(right), mix, action, id(profiles), id(support))
            if key not in frozen:
                frozen[key] = self._experiential_context_similarity_uncached(left, right, profiles, mix, support, action)
            return frozen[key]
        return self._experiential_context_similarity_uncached(left, right, profiles, mix, support, action)

    def _experiential_context_similarity_uncached(self, left, right, profiles, mix=0.5, support=None, action=None):
        left, right = set(left), set(right)
        sensory = self.sensory_similarity(left, right)
        if left == right:
            return sensory
        frozen = getattr(self, "_frozen_choice", None)
        def vector(tokens):
            ckey = ("fvec", tuple(tokens), action, id(profiles)) if frozen is not None else None
            if ckey is not None and ckey in frozen:
                return frozen[ckey]          # read-only below
            result = defaultdict(float)
            for token in tokens:
                for key, value in profiles.get(token, {}).items():
                    if action is None or key[0] == action:
                        result[key] += value
            packed = (result, sum(result.values()))
            if ckey is not None:
                frozen[ckey] = packed
            return packed
        (a, sa), (b, sb) = vector(left), vector(right)
        if not a or not b:
            return sensory
        overlap, union = _weighted_overlap(a, b, sa, sb)
        # One observed transition is one trial, regardless of feature count.
        # Shrink functional transfer toward perceptual evidence when either
        # context has little action-specific experience.
        if support is not None and action is not None:
            def confidence(tokens):
                ck = ("conf", tuple(tokens), action, id(support)) if frozen is not None else None
                if ck is not None and ck in frozen:
                    return frozen[ck]
                v = sum((n / (n + 2.0)) for t in tokens
                        for n in [support.get(t, {}).get(action, 0)]) / max(1, len(tokens))
                if ck is not None:
                    frozen[ck] = v
                return v
            mix *= min(confidence(left), confidence(right))
        return (1 - mix) * sensory + mix * overlap / union

    def representation_mix(self):
        """Learn relative predictive usefulness from issued transfer hypotheses."""
        _, stats = self._ltm()
        return stats.representation_mix(OBS_SCHEMA, ACTIONS)

    def experiential_context_discriminators(self, fresh=False):
        """Learn which observed features distinguish action consequences.

        Compare change distributions with and without each feature. No semantic
        labels or hidden environment state enter this representation.
        """
        _, stats = self._ltm()
        return {a: v for a, v in stats.discriminators(OBS_SCHEMA, fresh=fresh).items() if a in ACTIONS}

    def experience_forecasts(self, signal=None):
        """Retrieve action-conditioned alternatives from executed experiences only.

        Fractional evidence comes from shared sensory features, not the world's
        object catalogue, hidden reward table, or a fixed similarity cutoff.
        This is an initial episodic mechanism, not a learned semantic model.
        """
        observed = self.last_signal if signal is None else signal
        frozen = getattr(self, "_frozen_choice", None)
        if frozen is not None:
            key = ("forecast", None if observed is None else tuple(observed))
            if key not in frozen:
                frozen[key] = self._experience_forecasts_uncached(observed)
            # 읽기만 하는 결과라 복사하지 않는다(걸음이 끝나면 버려지는 저장값)
            return frozen[key]
        return self._experience_forecasts_uncached(observed)

    def _episode_statistics(self):
        """Derived evidence over all remembered experiences; reused within a step."""
        frozen = getattr(self, "_frozen_choice", None)
        if frozen is not None and "statistics" in frozen:
            return frozen["statistics"]
        profiles, profile_support = self.experiential_concept_profiles(with_support=True)
        stats = (profiles, profile_support, self.representation_mix(),
                 self.experiential_context_discriminators(fresh=frozen is None), None)
        if frozen is not None:
            frozen["statistics"] = stats
        return stats

    def _pair_index(self, action, relevance):
        """특징 짝(pair) 효과를 특징별로 찾아보게(걸음마다 한 번). 짝 전체를 매번 돌지 않는다."""
        frozen = getattr(self, "_frozen_choice", None)
        key = ("pairidx", action, id(relevance))
        if frozen is not None and key in frozen:
            return frozen[key]
        idx = defaultdict(list)
        for pair, w in relevance.items():
            if isinstance(pair, tuple):
                a, b = pair
                idx[a].append((b, w))
                idx[b].append((a, w))
        if frozen is not None:
            frozen[key] = idx
        return idx

    # 겪은 상황 묶음과 지금 상황이 닮은 정도는 겪은 것이 쌓이며 아주 천천히 바뀐다. 그래서 상황마다 셈해 둔 값을 쓰고,
    # 그 뒤로 겪은 걸음이 이만큼(또는 그때까지 겪은 것의 이 비율만큼) 늘면 다시 센다. 전에는 상상하는 상황마다 걸음마다
    # 모든 묶음을 새로 셈해서, 오래 살수록 한 걸음이 느려졌다(800걸음째 100걸음에 48초, 3000걸음이면 한 시간 넘게).
    # 묶음마다의 결과(무엇이 됐나)는 늘 지금 것을 쓴다 — 닮은 정도만 셈해 둔다.
    # 어릴 땐(살아온 걸음이 GB_CACHE_FROM 전) 겪은 것이 빨리 바뀌고 셀 것도 적어 늘 새로 센다. 걸음 밖에서 볼 때(예측 보기·
    # 다시 켠 뒤 견주기)도 늘 새로 센다 — 셈해 둔 값은 걸음 안에서 고를 때만 씀(다시 켜도 같은 예측).
    GB_CACHE_FROM = 200
    GB_REFRESH_MIN = 10
    GB_REFRESH_FRAC = 0.2

    def _group_bases(self, current, actions):
        """겪은 상황 묶음마다 지금 상황과 닮은 정도(감각·기능, 구별 특징으로 줄임).
        예측과 '얼마나 겪어 봤나'가 같은 값을 쓴다."""
        _, stats = self._ltm()
        now = int(self.lived or 0)
        if getattr(self, "_frozen_choice", None) is None or now < self.GB_CACHE_FROM:
            rows = {}                                   # 늘 새로 셈
        else:
            cache = getattr(self, "_gb_cache", None)
            if cache is None:
                cache = self._gb_cache = {}
            ckey = frozenset(current)
            ent = cache.get(ckey)
            if ent is None or now - ent["at"] > max(self.GB_REFRESH_MIN, ent["at"] * self.GB_REFRESH_FRAC) or now < ent["at"]:
                ent = cache[ckey] = {"at": now, "rows": {}}
            rows = ent["rows"]
        olds = getattr(self, "_gb_old", None)
        if olds is None:
            olds = self._gb_old = {}
        stat = None
        for action, g in stats.groups_for(OBS_SCHEMA, actions):
            rk = (action, g.before)
            old = olds.get(g.before)
            if old is None:
                old = olds[g.before] = set(g.before)
            row = rows.get(rk)
            if row is None:
                if stat is None:
                    stat = self._episode_statistics()
                row = rows[rk] = self._group_base(current, action, old, stat)
            yield (action, g, old) + row

    def _group_base(self, current, action, old, stat):
        """한 묶음(그 상황에서 그 행동)과 지금 상황이 닮은 정도: (감각, 기능, 둘을 섞은 것)."""
        profiles, profile_support, mix, discriminators, _ = stat
        if old == current:
            return 1.0, 1.0, 1.0
        perceptual = self.sensory_similarity(old, current)
        functional = self.experiential_context_similarity(old, current, profiles, mix=1.0, support=profile_support, action=action)
        relevance = discriminators.get(action, {})
        difference = old ^ current
        # 짝 중 하나만 다른 것: 다른 특징마다 그 짝을 찾아본다(둘 다 다르면 안 셈)
        idx = self._pair_index(action, relevance)
        interaction = sum(w for t in difference for other, w in idx.get(t, ()) if other not in difference)
        discount = 1.0 / (1.0 + sum(relevance.get(t, 0.0) for t in difference) + interaction)
        perceptual *= discount
        functional *= discount
        base = (1 - mix[action]) * perceptual + mix[action] * functional
        return perceptual, functional, base

    def _group_sums(self, g, frozen):
        """한 묶음의 결과 무게 합과 지금 기분에 맞춘 무게 합(한 걸음 안에서는 같은 값이라 한 번만 셈)."""
        key = ("gsum", id(g))
        if frozen is not None and key in frozen:
            return frozen[key]
        out = (sum(v for v in g.rev_mass.values() if v),
               sum(w / (1.0 + abs(self.mood - m / 100.0)) for m, w in g.rev_mood.items()) if g.rev_known else 0.0)
        if frozen is not None:
            frozen[key] = out
        return out

    def exploration_weights(self, signal):
        """그 상황에서 행동마다 '얼마나 덜 겪어 봤나'만(예측 결과 목록 없이). 상상한 다음 상황용."""
        frozen = getattr(self, "_frozen_choice", None)
        key = ("explore", tuple(signal))
        if frozen is not None:
            if key in frozen:
                return frozen[key]
            full = frozen.get(("forecast", tuple(signal)))
            if full is not None:
                frozen[key] = {a: f["exploration_weight"] for a, f in full.items()}
                return frozen[key]
        current = set(signal)
        support = {a: 0.0 for a in ACTIONS}
        known = {a: 0.0 for a in ACTIONS}
        mass = {a: 0.0 for a in ACTIONS}
        for action, g, old, perceptual, functional, base in self._group_bases(current, support):
            if not base:
                continue
            g_mass, g_mood = self._group_sums(g, frozen)
            support[action] += base * g_mass
            if g.rev_known:
                known[action] += base * g.rev_known
                mass[action] += base * g_mood
        out = {a: 1.0 / (1.0 + max(0.0, support[a] - known[a]) + mass[a]) for a in ACTIONS}
        if frozen is not None:
            frozen[key] = out
        return out

    def _experience_forecasts_uncached(self, observed):
        current = set(observed or ())
        votes = {a: defaultdict(float) for a in ACTIONS}
        state_mass = {a: 0.0 for a in ACTIONS}        # sum of similarity/(1+|mood-m|)
        state_known = {a: 0.0 for a in ACTIONS}       # sum of similarity with known mood
        direct_votes = {a: defaultdict(float) for a in ACTIONS}
        transfer_votes = {a: defaultdict(float) for a in ACTIONS}
        profiles, profile_support, mix, discriminators, _ = self._episode_statistics()
        channels = {a: [defaultdict(float), defaultdict(float)] for a in ACTIONS}
        _, stats = self._ltm()
        ckey = frozenset(current)
        oc = getattr(self, "_outcome_keys", None)
        if oc is None or len(oc) > 200000:               # 너무 커지면 비우고 다시 쌓음
            oc = self._outcome_keys = {}
        if observed is not None:
            # One pass over context groups (every remembered experience is in a group).
            for action, g, old, perceptual, functional, base in self._group_bases(current, votes):
                if not base:
                    continue
                same = current == old
                for after, mass in g.rev_mass.items():
                    if not mass:
                        continue
                    similarity = base * mass
                    # 지금 상황에 그 묶음의 바뀜(빠진 것·생긴 것)을 얹은 결과 — 같은 셋이면 늘 같아서 셈해 둔 것을 씀
                    okey = (ckey, g.before, after)
                    outcome = oc.get(okey)
                    if outcome is None:
                        if not same:
                            af = set(after)
                            outcome = tuple(sorted((current - (old - af)) | (af - old)))
                        else:
                            outcome = tuple(sorted(set(after)))
                        oc[okey] = outcome
                    if not same:
                        channels[action][0][outcome] += perceptual * mass
                        channels[action][1][outcome] += functional * mass
                    votes[action][outcome] += similarity
                    (direct_votes if current == old else transfer_votes)[action][outcome] += similarity
                if g.rev_known:
                    state_known[action] += base * g.rev_known
                    state_mass[action] += base * sum(w / (1.0 + abs(self.mood - m / 100.0))
                                                     for m, w in g.rev_mood.items())
        result = {}
        reliability = self.action_forecast_reliability(current)
        for action, outcomes in votes.items():
            support = sum(outcomes.values())
            calibrated = {outcome: sum(source[action][outcome] * reliability[action][kind]["reliability"]
                                      for kind, source in (("direct", direct_votes), ("transfer", transfer_votes)))
                          for outcome in outcomes}
            calibrated_total = sum(calibrated.values())
            alternatives = sorted(calibrated.items(), key=lambda x: (-x[1], x[0]))
            state_support = state_mass[action]
            legacy_support = max(0.0, support - state_known[action])
            result[action] = {"support": support, "state_support": state_support,
                "exploration_weight": 1.0 / (1.0 + legacy_support + state_support),
                "reliability": reliability[action], "representation_mix": mix[action],
                "alternatives": [{"signal": list(outcome), "weight": weight / calibrated_total,
                                  "direct_support": direct_votes[action][outcome],
                                  "transfer_support": transfer_votes[action][outcome],
                                  "perceptual_transfer": channels[action][0][outcome],
                                  "functional_transfer": channels[action][1][outcome]}
                                 for outcome, weight in alternatives],
                "prediction": list(alternatives[0][0]) if alternatives and
                    (len(alternatives) == 1 or alternatives[0][1] > alternatives[1][1]) else None}
        return result

    def imagine_action_sequences(self, signal=None, *, depth=2, width=8, first_action=None):
        """Bounded counterfactual rollout of learned transitions; never learn from it.

        Weights are conditional model weights, not verified future probabilities.
        Unknown branches terminate rather than inventing observations.
        """
        if depth < 1 or not 1 <= width <= 32 or depth * width > 1024:
            raise ValueError("rollout bounds exceeded")      # 깊이는 자라며 늘 수 있다(한 번에 하는 일의 양만 막음)
        observed = self.last_signal if signal is None else signal
        if observed is None:
            return []
        frontier = [{"signal": list(observed), "steps": [], "weight": 1.0}]
        cache = {}
        for _ in range(depth):
            expanded = []
            for path in frontier:
                key = tuple(sorted(set(path["signal"])))
                if key not in cache:
                    cache[key] = self.experience_forecasts(key)
                for action, forecast in cache[key].items():
                    if not path["steps"] and first_action is not None and action != first_action:
                        continue
                    # 사람처럼 가능성 높은 몇 가지만 떠올린다(상상 폭 제한) — 가능성 대부분(PROSPECT_MASS)을 차지하는 것까지만,
                    # 아주 드문 것은 안 떠올림(다음 걸음 '해 보면 새로울까'와 같게). 2026-12-09: 수백 번 해 봐도 거의 안 되던
                    # 결과(대답 화면에서 두 번 누르면 폴더가 열림, 2%→0%)를 계획의 끝으로 떠올려 '고쳐 가기'로 같은 걸 되풀이했다
                    alternatives, mass = [], 0.0
                    for alt in sorted(forecast["alternatives"], key=lambda x: -x["weight"])[:IMAGINE_TOP]:
                        alternatives.append(alt)
                        mass += alt["weight"]
                        if mass >= PROSPECT_MASS:
                            break
                    for alternative in alternatives:
                        outcome = list(alternative["signal"])
                        expanded.append({"signal": outcome,
                            "steps": path["steps"] + [{"action": action,
                                "before": list(path["signal"]), "after": outcome,
                                "support": forecast["support"]}],
                            "weight": path["weight"] * alternative["weight"],
                            "source": "imagined"})
            if not expanded:
                return frontier if frontier[0]["steps"] else []
            frontier = sorted(expanded, key=lambda p: -p["weight"])[:width]
        return frontier

    def sensory_word_hypotheses(self, features, lang="ko"):
        """Soft evidence from sensory/speech co-occurrence, not known-object labels."""
        query = set(features)
        votes = defaultdict(float)
        seen_references = set()
        for row in self.sensory_word_experiences:
            if row["lang"] != lang:
                continue
            sources = (row.get("vision_source"), row.get("audio_source"))
            if any(sources):
                key = (tuple(sorted(set(row["features"]))), sources, row["lang"], row["word"])
                if key in seen_references:
                    continue
                seen_references.add(key)
            old = set(row["features"])
            if query and old:
                votes[row["word"]] += self.sensory_similarity(query, old)
        total = sum(votes.values())
        return {word: value / total for word, value in votes.items() if value > 0} if total else {}

    def experiential_action_weights(self, forecasts):
        """Explore competing observed consequences, not a predefined reward.

        Gini disagreement is a bounded exploration drive; it is not a goal
        or a claim of semantic understanding. Unseen actions retain coverage.
        """
        # Disagreement alone also rewards irreducible noise. Scale it by
        # effective observed support so repeated noisy outcomes do not keep
        # attracting attention as strongly as poorly understood outcomes.
        return {action: f["exploration_weight"] * (1.0 +
                max(0.0, 1.0 - sum(a["weight"] ** 2 for a in f["alternatives"]))
                / (1.0 + f["support"]))
                if f["alternatives"] else f["exploration_weight"]
                for action, f in forecasts.items()}


    def prospective_exploration_weights(self, forecasts):
        """Use imagined next observations to expose gaps in future experience.

        No imagined outcome is learned. Unknown first actions keep their
        original exploration drive; future coverage is not a task reward.
        """
        result = {a: 0.0 for a in ACTIONS}
        cache = {}
        for action, forecast in forecasts.items():
            alternatives = forecast["alternatives"]
            scale = 1.0
            if alternatives:
                # 가능성 대부분(PROSPECT_MASS)을 차지하는 결과만 떠올린다(아주 드문 것은 안 떠올림)
                picked, mass = [], 0.0
                for alt in sorted(alternatives, key=lambda x: -x["weight"]):
                    picked.append(alt)
                    mass += alt["weight"]
                    if mass >= PROSPECT_MASS:
                        break
                alternatives, scale = picked, (1.0 / mass if mass else 1.0)
            for alternative in alternatives:
                key = tuple(sorted(set(alternative["signal"])))
                if key not in cache:
                    future = self.exploration_weights(key)
                    cache[key] = sum(future[a] for a in ACTIONS) / len(ACTIONS)
                result[action] += alternative["weight"] * scale * cache[key]
        return result

    def choose_action(self):
        forecasts = self.experience_forecasts()
        # Explore by gaps in actual contextual experience, not external task reward.
        weights = self.experiential_action_weights(forecasts)
        prospective = self.prospective_exploration_weights(forecasts)
        # Future coverage is relative to the current context: a common
        # baseline must not dilute differences between imagined outcomes.
        baseline = sum(f["exploration_weight"] for f in forecasts.values()) / len(ACTIONS)
        weights = {a: w * (1.0 + prospective[a] / baseline)
                   for a, w in weights.items()}
        # (예전 세상에서 들은 두 단어 문장이 '다시 보러 가기'로 끌던 몫은 2026-12-09에 그 문장 듣기와 함께 뺌)
        # '내가 하면 뭔가 바뀌는' 행동에 끌린다(타고난 끌림, 보상 아님).
        # 겪어 보니 아무것도 안 바뀌는 행동은 덜 하게 된다. 조금은 계속 해 본다.
        effect = self.expected_change(forecasts)
        weights = {a: w * (0.2 + effect[a]) for a, w in weights.items()}
        # 말 걸기(묻기)는 나눌 새것이 있을 때(진행기록 158): 말할 수 있는 것을 그 사람과 이미 다 나눴으면 말을 걸 까닭이 없다
        acts = [a for a in ACTIONS if not (a == "ask" and self._nothing_new_to_share(getattr(self, "_env", None)))]
        # 끌림이 가장 큰 것을 한다(같으면 몸 동작 차례) — 운으로 뽑지 않는다(진행기록 136). 해 볼수록 그 끌림이 줄어 다른 걸 해 본다.
        return max(acts, key=lambda a: (weights[a], -ACTIONS.index(a)))

    def expected_change(self, forecasts):
        """행동마다 '겪어 본 바로는 지금 보이는 것이 얼마나 바뀌나'(0~1). 안 해 본 건 1."""
        current = set(self.last_signal or ())
        out = {}
        for a in ACTIONS:
            alts = forecasts.get(a, {}).get("alternatives") or []
            if not alts or not current:
                out[a] = 1.0
                continue
            change = 0.0
            for alt in alts:
                after = set(alt["signal"])
                # 화면이 보여 주는 '안 바뀜/더 없음'이면 바뀐 게 없다
                if "chg:same" in after or "chg:end" in after:
                    continue
                change += alt["weight"]
            out[a] = min(1.0, change)
        return out

    def plan_reliability(self, steps):
        """Learn from observed terminal attempts; unexecuted suffixes are not evidence."""
        frozen = getattr(self, "_frozen_choice", None)
        if frozen is not None:
            key = ("plan", json.dumps(steps, sort_keys=True, ensure_ascii=False))
            if key not in frozen:
                frozen[key] = self._plan_reliability_uncached(steps)
            return frozen[key]
        return self._plan_reliability_uncached(steps)

    def _plan_reliability_uncached(self, steps):
        """Verified plan evidence is indexed once by its action/change signature."""
        hits = misses = 0.0
        local_hits = local_misses = 0.0
        if not steps:
            return 0.5
        _, stats = self._ltm()
        import long_memory
        for n in range(1, len(steps) + 1):
            candidate = steps[:n]
            for rec in stats.plan_records(OBS_SCHEMA, long_memory.LearningStats.signature(candidate)):
                if rec["n"] != n:
                    continue
                if not rec["failed"] and len(steps) != n:
                    continue      # a matched step is evidence only for its executed prefix
                old = rec["path"]
                weight = 1.0
                for x, y in zip(old, candidate):
                    xb, yb = set(x["before"]), set(y["before"])
                    if xb != yb:
                        weight *= self.sensory_similarity(xb, yb)
                exact = weight > 0 and all(x["action"] == y["action"] and
                            set(x["before"]) == set(y["before"]) and
                            set(x["after"]) == set(y["after"]) for x, y in zip(old, candidate))
                if exact:
                    local_hits += rec["matched"]
                    local_misses += rec["failed"]
                else:
                    hits += weight * rec["matched"]
                    misses += weight * rec["failed"]
        borrowed = hits + misses
        scale = 1.0 / ((1.0 + borrowed) * (1.0 + local_hits + local_misses))
        return (1 + local_hits + scale * hits) / (2 + local_hits + local_misses + scale * borrowed)

    def select_experiential_plan(self):
        """Continue a grounded imagined path only after its predicted observation.

        Plans are hypotheses, not observations. The latest executed episode is
        the durable continuation token; unrelated input invalidates it.
        """
        if self.episodes:
            previous = self.episodes[-1]
            plan = previous.get("experiential_plan") or {}
            remaining = plan.get("remaining", [])
            if (previous.get("source") == "simulated_environment"
                    and previous.get("tick") == self.lived
                    and plan.get("matched") and remaining
                    and set(remaining[0]["before"]) == set(self.last_signal or ())):
                step = remaining[0]
                forecast = self.experience_forecasts()[step["action"]]
                if any(set(a["signal"]) == set(step["after"]) for a in forecast["alternatives"]):
                    return step["action"], remaining, "continued"
        action = self.choose_action()
        # Prefer plausible paths leading to poorly explored contexts, without
        # specifying a desired environmental outcome or external reward.
        # After a genuine prediction error, retain the previous intended
        # destination as a hypothesis, not a fact. Rebuild from current evidence.
        repair_target = None
        if self.episodes:
            previous = self.episodes[-1]
            old = previous.get("experiential_plan") or {}
            if (previous.get("source") == "simulated_environment"
                    and previous.get("tick") == self.lived
                    and not old.get("matched") and old.get("destination")
                    and set(previous.get("after") or ()) == set(self.last_signal or ())):
                repair_target = set(old["destination"])
        # Repair may require a different first action. Search each action's
        # learned branches separately so global beam pruning cannot hide it.
        paths = self.imagine_action_sequences(depth=2, width=8, first_action=action)
        if repair_target is not None:
            repair_paths = [p for candidate in ACTIONS
                            for p in self.imagine_action_sequences(depth=2, width=8, first_action=candidate)
                            if set(p["signal"]) == repair_target]
            if repair_paths:
                path = max(repair_paths, key=lambda p: p["weight"] * self.plan_reliability(p["steps"]))   # 운으로 안 뽑음(136)
                return path["steps"][0]["action"], path["steps"], "repaired"
        if not paths:
            return action, [], "unplanned"
        coverage = {}
        for path in paths:
            key = tuple(sorted(set(path["signal"])))
            if key not in coverage:
                f = self.experience_forecasts(key)
                coverage[key] = sum(v["exploration_weight"] for v in f.values()) / len(ACTIONS)
        weights = [p["weight"] * self.plan_reliability(p["steps"]) * coverage[tuple(sorted(set(p["signal"])))] for p in paths]
        path = paths[max(range(len(paths)), key=lambda i: (weights[i], -i))]    # 가장 나은 길(운으로 안 뽑음 — 136)
        return action, path["steps"], "formed"

    def grounded_object_evidence(self):
        """Active sensory annotations, not proof of identity or understanding."""
        result = {}
        for row in self.labeled_observations:
            if row.get("superseded_by") or not row.get("event_id") or not row.get("features"):
                continue
            obj = row["object"]
            entry = result.setdefault(obj, {})
            entry[row["event_id"]] = {k: row.get(k) for k in
                ("word", "lang", "features", "modality", "reported_source")}
        return result

    def _count_known(self):
        """Compatibility metric: objects with retained sensory annotation evidence."""
        return len(self.grounded_object_evidence())

    def _require_valid_learning_state(self):
        if getattr(self, "_durable_failed", False):
            raise RuntimeError("reload durable state before retrying")


    # ───────────── 평생 기억 ─────────────
    def _ltm(self):
        """(장부, 학습 통계). 처음 쓸 때 장부를 열고, 있던 기억으로 통계를 다시 쌓는다."""
        lm = getattr(self, "_long", None)
        if lm is None:
            import long_memory
            path = long_memory_path()
            store = long_memory.ExperienceStore(path)
            stats = long_memory.LearningStats()
            if store.count() and self.lived == 0 and not getattr(self, "_legacy_episodes", None):
                # 새로 태어난 아기인데 장부가 남아 있다 → 지우지 않고 옆으로 옮겨 보관
                store.close()
                import time as _t
                for suffix in ("", "-wal", "-shm"):
                    if os.path.exists(path + suffix):
                        os.replace(path + suffix, path + f".보관-{int(_t.time())}" + suffix)
                store = long_memory.ExperienceStore(path)
            if store.count():
                if store.max_tick() > self.lived:
                    store.drop_after(self.lived)      # 저장 전에 꺼진 만큼만 되돌림(저장 파일과 맞춤)
                for ep in store.iter_all():
                    stats.add(ep)
            else:
                legacy = getattr(self, "_legacy_episodes", None) or list(self.episodes)
                for ep in legacy:                      # 장부 없던 때의 기억을 옮긴다
                    store.append(ep, title=ep.get("screen_title"))
                    stats.add(ep)
                store.commit()
            self._legacy_episodes = None
            self._long = lm = (store, stats)
        return lm

    def _remember(self, ep):
        """겪은 걸 평생 기억에 넣는다(지우지 않음)."""
        store, stats = self._ltm()
        store.append(ep, title=ep.get("screen_title"))
        stats.add(ep)

    def _close_long_memory(self):
        lm = getattr(self, "_long", None)
        if lm is not None:
            try:
                lm[0].close()
            except Exception:
                pass
        self._long = None

    def recall(self, word=None, *, title=None, action=None, since=None, until=None, limit=20):
        """기억 꺼내기: 단어·화면·행동·시간으로 바로 찾는다."""
        return self._ltm()[0].recall(word=word, title=title, action=action,
                                     since=since, until=until, limit=limit)

    def memory_size(self):
        store, stats = self._ltm()
        return {"remembered": store.count(), "executed": dict(stats.counts),
                "context_groups": len(stats.groups), "file": store.path}

    # ───────────── 컴퓨터 세상 (몸 없는 컴퓨터로 사는 것) ─────────────
    # ── 밖(다시 짜기 ⑦, 2026-12-14 사용자가 정함) ──
    #  1) 사용자와 같이 나간다: 밖 스위치(인터넷·화면)는 사용자가 켠다. 사이트에서 사용자가 무언가 한 지(말하기·👍👎·
    #     대답하기·스위치·혼자 가도 되는 곳 고치기) PARENT_USER_FRESH초(10분) 안이면 같이 있는 것.
    #  2) 혼자 가도 되는 곳(outside_places, 사용자가 사이트에서 하나씩 넣음, 처음엔 없음): 사용자가 없을 때는 그곳에서만
    #     머문다. 그곳이 아니면 집으로.
    #  3) 막히면 집으로: 지금 코드가 막혔다고 보는 것(캡차, 멈춤)만. 캡차는 사용자가 사이트에서 무언가 하면 다시 나가고,
    #     멈춤은 화면 설정(스위치)을 다시 켜야 풀린다.
    #  4) 집 상태 그대로: 나가 있는 동안 집 세상은 _home_env로 남겨 두고, 저장에도 "home"으로 남긴다.
    #  5) 사람이 쓰는 중이면 묻고 10분 대답 없으면 쓰는 규칙(screen_world.may_control)은 그대로.
    def _out_with_user(self):
        seen = [t for t in (getattr(self, "_user_seen_at", None), _OUT_SWITCH_AT) if t is not None]
        last = max(seen) if seen else None
        fresh = float(_config_value("PARENT_USER_FRESH", 600))
        return last, (last is not None and time.time() - last < fresh)

    def _outside_places(self):
        st = getattr(self, "outside_state", None)
        return list((st or {}).get("places") or []) if isinstance(st, dict) else []

    def _at_allowed_place(self, env):
        """혼자 가도 되는 곳에 있나: 넣어 둔 이름이 지금 주소·창 제목·화면 출처 안에 있으면(대소문자 안 가림)."""
        places = [p.lower() for p in self._outside_places() if p]
        if not places:
            return False
        here = []
        try:
            here.append(env.page_url() if hasattr(env, "page_url") else None)
        except Exception:
            pass
        scr = getattr(env, "screen", None)
        for k in ("title", "source", "url"):
            here.append(getattr(scr, k, None))
        here = [str(h).lower() for h in here if h]
        return any(p in h for p in places for h in here)

    def _where_to_be(self):
        """어디에 있어야 하나 → (세상 종류, 집으로 온 까닭)."""
        out = "screen" if SETTINGS.get('screen') else ("internet" if SETTINGS.get('internet') else None)
        if out is None:
            return "simulation", None
        stop = getattr(self, "_out_stop", None)
        if stop and stop[1] == _OUT_SWITCH_N:
            return "simulation", "멈춤 — 화면 설정을 다시 켜야 나가요: " + str(stop[0])
        last, with_user = self._out_with_user()
        stuck = getattr(self, "_out_stuck_at", None)
        if stuck is not None and (last is None or last <= stuck):
            return "simulation", "막혀서 돌아옴 — 사이트에서 무언가 하시면 다시 같이 나가요"
        env = getattr(self, "_env", None)
        here = getattr(env.source, "kind", None) if env is not None else None
        if here == out:
            if getattr(env, "stopped", None):
                self._out_stop = (env.stopped, _OUT_SWITCH_N)
                return "simulation", "멈춤 — 화면 설정을 다시 켜야 나가요: " + str(env.stopped)
            if getattr(env, "blocked", None) == "captcha":
                self._out_stuck_at = time.time()
                return "simulation", "로봇 확인(캡차) 화면에서 막혀서 돌아옴"
        if with_user:
            return out, None
        if here == out and self._at_allowed_place(env):
            return out, None
        if here == out:
            return "simulation", "사이트에서 10분 넘게 아무것도 안 하셨고, 혼자 가도 되는 곳이 아니라서 돌아옴"
        return "simulation", None

    def _leave_outside(self, env):
        old_watch = getattr(env, "watcher", None) if env is not None else None
        if old_watch is not None and hasattr(getattr(old_watch, "events", None), "stop"):
            old_watch.events.stop()          # 세상을 바꾸면 예전 '사람 보기'는 끈다

    def _active_world(self):
        """지금 사는 세상(ComputerWorld — 집(시뮬)·진짜 인터넷·진짜 화면). 밖에는 사용자와 같이 나가고, 사용자가 없으면
        혼자 가도 되는 곳에서만 머물고, 막히면 집으로 돌아온다(⑦). 나가 있는 동안 집은 그대로 남는다."""
        env = getattr(self, "_env", None)
        if (env is not None and getattr(env.source, "kind", None) != "simulation"
                and getattr(self, "_out_gen", None) != _OUT_SWITCH_N):
            self._leave_outside(env)         # 스위치를 다시 눌렀다 — 밖 세상은 새로(집은 그대로)
            self._env, self._home_env = getattr(self, "_home_env", None), None
        want, why = self._where_to_be()
        env = getattr(self, "_env", None)
        here = getattr(env.source, "kind", None) if env is not None else None
        if env is not None and here == want:
            return env
        if env is not None and here != "simulation":
            self._leave_outside(env)
        if want == "simulation":
            home = getattr(self, "_home_env", None)
            self._home_env = None
            if env is not None and here != "simulation":
                self.out_why = why
                self._clog("🏠 집으로 돌아옴 — " + (why or "밖 스위치가 꺼짐"))
            if home is not None:
                self._env = home
                return home
            return self._build_world(want)
        if here == "simulation":
            self._home_env = env             # 집은 그대로 남겨 둔다
        elif here is None and getattr(self, "_home_env", None) is None:
            st = getattr(self, "computer_env_state", None) or {}
            if st.get("home") is not None or st.get("kind") == "simulation":
                self._home_env = self._build_world("simulation")
        self.out_why = None
        self._out_gen = _OUT_SWITCH_N
        self._clog("🚪 밖으로 나감 — " + ("화면" if want == "screen" else "인터넷"))
        return self._build_world(want)

    def _build_world(self, want):
        """세상 하나를 새로 만든다(집이면 저장된 집 상태로)."""
        import computer_world as cw
        files = None
        if want == "screen":
            return self._make_screen_world(want)
        if want == "internet" and _config_value("WEB_BY_SCREEN", True):
            try:
                env = self._make_screen_world(want)     # 인터넷도 사람처럼 화면으로
            except ImportError:
                env = None
            if env is not None:
                return env
        if want == "internet":
            src = None
            try:
                import config
                everywhere = getattr(config, "WEB_EVERYWHERE", True)
            except Exception:
                everywhere = True
            if everywhere:
                try:
                    import web_source as ws   # 위키백과만이 아니라 어느 사이트든
                    src = ws.WebSource(ws.default_start_urls(), search=ws.default_search())
                except ImportError:
                    src = None
            if src is None:
                src = cw.RealSource(seed_titles=self._computer_seed_words)
            person = cw.RealPerson()
            try:
                import config
                if getattr(config, "ALLOWED_FOLDERS", None):
                    files = cw.RealFiles(config.ALLOWED_FOLDERS, getattr(config, "ALLOWED_PROGRAMS", ()))
            except Exception as e:
                print("허락한 폴더를 못 엶:", e)
        else:
            src = cw.SimSource(_sim_entries(), foreign=_foreign_entries())   # 사전엔 다른 나라 말·번역도(컴퓨터 강점)
            # 부모 자리: 실제로 쓸 땐 사용자·올라마(parent.py), 개발·시험엔 코드로 만든 가짜 부모(None → SimPerson)
            person = self._parent_seat(src) if PARENT_SEAT else None
            # 집 PC의 내 문서는 사전 낱말 일부만(사람 PC처럼) — 사전은 전부, 집 PC의 '사전' 프로그램으로(인터넷 아님 —
            # 인터넷은 밖, 2026-12-09)
            files = cw.SimFiles(cw.home_documents(_sim_entries()))
        env = cw.ComputerWorld(src, person=person, seed=self.lived, files=files)
        if want == "internet":
            # 진짜 PC 프로그램은 사람이 그걸 부탁했을 때만 실행한다
            def guard(path, me=self):
                g = getattr(me, "current_goal", None) or {}
                return g.get("from") == "human" and bool(g.get("word")) and g["word"] in path
            env.run_guard = guard
        st = getattr(self, "computer_env_state", None) or {}
        if st.get("kind") == want:
            env.restore(st.get("state"))
        elif want == "simulation" and st.get("home") is not None:
            env.restore(st.get("home"))  # 밖에 있을 때 저장했으면 집은 "home"에 있다
        goal = (getattr(self, "current_goal", None) or {}).get("word")
        if goal and hasattr(env.person, "waiting_for"):
            env.person.waiting_for = goal
        self._env = env
        if getattr(self, "_lang", None) is not None:
            self._lang[0].add_prior(getattr(src, "vocab", ()))
        return env

    def _parent_seat(self, src):
        """집의 부모 자리: 사이트의 사용자, 사용자가 없을 땐 이 PC의 올라마(2026-12-09 사용자가 정함)."""
        import computer_world as cw
        import parent
        try:
            ollama = parent.OllamaParent(parent.OllamaClient(), source=src)
        except ValueError as e:
            print("올라마를 부모 자리에 못 씀:", e)
            ollama = None
        seat = parent.ParentSeat(cw.RealPerson(), ollama)
        if getattr(self, "_user_seen_at", None) is not None:
            seat.note_user(self._user_seen_at)
        return seat

    def note_user_here(self):
        """사용자가 사이트에서 말하기·👍👎·대답하기를 했다(곁에 있음) — 그동안 부모 자리는 사용자."""
        self._user_seen_at = time.time()
        for env in (getattr(self, "_env", None), getattr(self, "_home_env", None)):
            seat = getattr(env, "person", None)
            if hasattr(seat, "note_user"):
                seat.note_user(self._user_seen_at)

    def outside_view(self):
        """사이트용: 아기가 지금 집인지 밖인지, 혼자 가도 되는 곳, 집으로 온 까닭."""
        env = getattr(self, "_env", None)
        kind = getattr(env.source, "kind", None) if env is not None else None
        return {"where": "집" if kind in (None, "simulation") else ("화면" if kind == "screen" else "인터넷"),
                "places": self._outside_places(), "why": getattr(self, "out_why", None)}

    def set_outside_place(self, place, add=True):
        """사용자가 사이트에서 혼자 가도 되는 곳(사이트 주소나 프로그램 이름)을 하나 넣거나 뺀다."""
        place = str(place or "").strip()
        with self.lock:
            self.note_user_here()
            places = self._outside_places()
            if place and add and place not in places:
                places.append(place)
            elif place and not add and place in places:
                places.remove(place)
            self.outside_state = dict(self.outside_state if isinstance(getattr(self, "outside_state", None), dict) else {},
                                      places=places)
            self.save()
        return self.outside_view()

    def _seat_think(self):
        """걸음 사이: 부모 자리의 올라마가 생각한다(아기 잠금 밖 — 생각하는 동안에도 사이트·채팅이 안 멈추게).
        아기가 물은 것에 대답했으면 사용자가 사이트에서 대답한 것과 같은 길로 아기에게 간다."""
        seat = getattr(getattr(self, "_env", None), "person", None)
        if not hasattr(seat, "think"):
            return
        try:
            seat.think()
        except Exception as e:
            print("부모 자리(올라마) 문제:", type(e).__name__, str(e)[:80])
        for word, text, understood in seat.take_answers():
            self.answer_question(word, text or "", understood, who=getattr(seat.ollama, "kind", "ollama"), save=False)

    def _seat_wants_thought(self):
        seat = getattr(getattr(self, "_env", None), "person", None)
        return bool(hasattr(seat, "wants_to_think") and seat.wants_to_think())

    def _make_screen_world(self, want):
        """진짜 화면 세상. want == "internet"이면 브라우저 창을 띄워 인터넷도 화면으로 읽는다(사람처럼).
        화면 장치가 없으면(인터넷일 때) None → 예전처럼 페이지 원본을 읽는다."""
        import computer_world as cw
        import screen_world as sw
        io = sw.make_io()
        missing = list(getattr(io, "missing", None) or [])
        if want == "internet" and missing:
            print("인터넷을 화면으로 보려면 필요한 것:", ", ".join(missing), "— 그동안은 페이지 원본을 읽어요")
            return None
        starts = []
        try:
            import web_source as ws     # 시작 주소(config.WEB_START_URLS)
            starts = ws.default_start_urls()
        except ImportError:
            pass
        search_pages = list(_config_value("WEB_SEARCH_PAGES", []) or [])
        if want == "internet":
            env = sw.BrowserWorld(io, person=cw.RealPerson(), seed=self.lived, start_urls=starts,
                                  browsers=_config_value("WEB_BROWSERS", ["chrome", "edge"]),
                                  search_pages=search_pages)
        else:
            env = sw.ScreenWorld(io, person=cw.RealPerson(), seed=self.lived)
            env.search_pages = search_pages
        try:
            import download_guard as dg   # 내려받은 파일은 VirusTotal로 확인(지문만, 파일은 안 올림)
            env.guard = dg.DownloadGuard(dg.default_folders(), dg.VirusTotal(dg.api_key()))
            if not dg.api_key():
                print("내려받은 파일 확인: VirusTotal 키가 없어서 새 파일은 '확인 못 함'으로 두고 열지 않아요(config.VIRUSTOTAL_API_KEY)")
        except ImportError:
            pass
        if _config_value("WATCH_PERSON", True):
            try:
                import person_watch as pw      # 사람이 하는 걸 보고 배우기(따라 하기·같이 보기)
                events = pw.make_events(io)
                if getattr(events, "missing", None):
                    print("사람이 하는 걸 보려면 필요한 것:", events.missing)
                else:
                    env.watcher = pw.PersonWatcher(io, events)
            except ImportError:
                pass
        st = getattr(self, "computer_env_state", None) or {}
        if st.get("kind") == want:
            env.restore(st.get("state"))
        if missing:
            print("진짜 화면에 필요한 것:", ", ".join(missing))
        self._env = env
        return env

    def _computer_seed_words(self):
        """진짜 인터넷 시작 화면에 보일 단어: 궁금한 것 → 읽은 것 → 주변 단어."""
        words = [w for w, _ in sorted(getattr(self, "curiosity", {}).items(), key=lambda x: -x[1])[:8]]
        if len(words) < 8:
            words += [t for t in list(getattr(self, "read_pages", {}))[-8:] if t not in words]
        if len(words) < 8 and getattr(self.world, "nouns", None):
            words += [n for n in self.world.nouns[:16] if n not in words]
        return words[:8]

    def _computer_interest(self, env):
        cur = getattr(self, "curiosity", {})
        read = getattr(self, "read_pages", {})
        seen = getattr(self, "grounding", {})
        heard = getattr(self, "heard_answers", {})
        morph = self._language()[0]
        idx = self._reply_words()
        # 지금 화면에서 바탕으로 들리는 낱말(174·176)엔 눈길이 가지 않는다(178): 전에 쌓인 궁금함도(177), 누를 수 있음·새로움도
        # 치지 않음 — 들을 때 바탕인 것에 눈길이 안 가듯(174). 177은 궁금함만 뺐더니, 새 화면처럼 모두 궁금함이 없을 땐 바탕인
        # 낱말도 다른 것과 같아 스스로 '네'·'더'를 물음 칸에 쳤다(잰 것 177 이어 살기, 씨앗 13).
        vis = [env.screen.resolve(t_) or morph.split(t_)[0] for t_ in env.screen.visible()]
        plain = self._background_pieces(vis, vis) if vis else set()
        def interest(word):
            # 궁금함 + 누를 수 있음 + 새로움. 많이 읽었거나, 물어도 알맹이 없는 대답만 들었거나('몰라' 같은 것 — 겪어서 가림,
            # 진행기록 137) 못 알아들었다는 반응만 받은 건 덜 궁금하다.
            link = 1.0 if env.screen.resolve(word) else 0.0
            # 본 횟수는 내가 단어를 나눈 대로 센다(본 것과 같은 이름으로 봐야 새로움이 줄어든다)
            key = word if word in seen else morph.split(word)[0]
            novelty = 1.0 / (1.0 + seen.get(key, {}).get("글자로만", 0))
            dead_ends = sum(1 for a in heard.get(word, [])
                            if ("asked" in a and self._empty_reply(a.get("text"), idx)) or a.get("understood") is False)
            dead_ends += 1 if word in (getattr(self, "open_questions", None) or {}) else 0   # 물어 놓고 기다리는 중
            opened = read.get(word, {}).get("times", 0) + seen.get(word, {}).get("열어봄", 0)
            # 요즘 배움이 느는 곳(무리)의 말이면 더 끌린다
            grow = 1.0 + self.LP_WEIGHT * lpm.pull(self._region_of(word)) if self._region_of(word) else 1.0
            if word in plain:
                return 0.0
            return grow * (cur.get(word, 0) + link + novelty) / ((1.0 + opened) * (1.0 + dead_ends))
        lpm = self._lp()
        return interest

    def _sees_what_it_seeks(self, env):
        """부탁받은 것(마음에 둔 이름)이 지금 화면에 누를 수 있게 보이고, 아직 거기 가 있지 않은가."""
        goal = (getattr(self, "current_goal", None) or {}).get("word")
        tgt = env.focus
        if not goal or not tgt:
            return False
        if env.screen.kind not in ("results", "home", "folder") and env.screen.title in (tgt, str(tgt).rsplit(".", 1)[0]):
            return False            # 이미 그걸 열어 놓았다(찾기 결과 화면 제목은 찾은 말이라 빼고 본다)
        if self._leads_elsewhere(self._node_of(env.screen), tgt) and not self._curious_goal():
            return False            # 전에 눌러 보니 찾는 게 아닌 곳(폴더 등)으로 갔다
        # 스스로 궁금해서 잡은 일은 폴더라도 그것을 열어 보는 것이 그 일이다(144) — 손을 뻗는다(진행기록 150: 전엔 여기서
        # 막혀, 전에 열어 본 폴더 '내파일'을 스스로 잡은 일로 150걸음 동안 못 끝내고 그 사이 '내파일'을 22번 연달아 물음)
        return any(env.screen.resolve(t) == tgt for t in env.screen.visible())

    def _curious_goal(self, g=None):
        """스스로 궁금해서 잡은 일인가(자꾸 마주친 것·물었을 때 몰랐던 것, 그것을 다시 해 보기): 그것을 직접 눌러 보고 어떻게
        되는지 보면 알아낸 것 — 폴더처럼 내용 화면이 아닌 것도(진행기록 144)."""
        g = g if g is not None else (getattr(self, "current_goal", None) or {})
        return g.get("from") == "self" or (g.get("from") == "retry" and g.get("origin") in ("self", None))

    def _leads_to(self, node, name):
        """머릿속 지도: 그 화면에서 그걸 누르면 갔던 화면의 종류(모르면 None)."""
        dest = self._maps()["edges"].get(node, {}).get(name)
        return dest.split(":", 1)[0] if dest else None

    def _leads_elsewhere(self, node, name):
        """머릿속 지도에 '그 화면에서 그걸 누르면 어디로 가는지'가 있고, 그곳이 내용이 있는 화면이 아니다(눌러 보니 같은
        이름의 폴더였다) — 이름이 같아도 찾는 그것은 아니다. 가 본 곳을 아는 아이는 같은 이름이 붙은 다른 곳으로 다시 가지
        않는다(머릿속 지도 — Tolman 1948). 내용이 있는 화면(파일 등)은 바라는 것이 아니어도 거쳐 가는 길일 수 있어 막지
        않는다(프로그램 파일을 열어야 실행할 수 있음)."""
        if not (getattr(self, "current_goal", None) or {}).get("word"):
            return False
        kind = self._leads_to(node, name)
        return kind is not None and kind not in self.CONTENT_KINDS

    def _computer_focus(self, env):
        g = getattr(self, "current_goal", None) or {}
        goal = g.get("word")
        if goal:
            env.focus = goal            # 부탁받은 것을 계속 마음에 둔다
            # 화면에 그 말로 시작하는 링크가 여럿이면('사과'·'사과.txt'), 이 말투의 부탁에
            # 어떤 꼬리를 눌렀을 때 사람이 좋아했는지 겪은 대로 고른다. 모르면 골고루 해 본다.
            cands = []
            for t in env.screen.visible():
                name = env.screen.resolve(t)
                if name and (name == goal or (name.startswith(goal) and name[len(goal):len(goal) + 1] == ".")):
                    cands.append(name)
            here = self._node_of(env.screen)
            keep = [c for c in cands if not self._leads_elsewhere(here, c)]
            if keep and not self._curious_goal(g):
                cands = keep                # 눌러 보니 폴더였던 것은 빼고(다 그렇다면 그대로) — 스스로 궁금한 일은 폴더도 그것(150)
            kinds = self._goal_kinds()
            # (전엔 '실행해야 하는 부탁이면 파일로 가는 것도 거쳐 가는 길'로 남겼다 — 프로그램 파일을 열고 실행하던 때. 집이
            # 윈도우처럼 바뀌어 프로그램은 두 번 누르면 바로 켜지므로 뺌, 2026-12-09)
            wrong = [c for c in cands if self._leads_to(here, c) not in (None,) + tuple(kinds)]
            if wrong and len(wrong) < len(cands):
                # 눌러 보니 지금 바라는 종류가 아니던 것은 빼고(이번에 반응 없던 종류 등) — 아직 안 눌러 본 건 해 볼 만하다
                # (전에는 눌러 봐서 아는 것만 골라서, 같은 이름의 프로그램처럼 안 눌러 본 걸 끝내 안 해 봤다)
                cands = [c for c in cands if c not in wrong]
            tried = [c for c in cands if c not in (g.get("no_run") or [])]
            if tried and self._wants_output():
                cands = tried               # 실행해 봤는데 안 된 것은 빼고(같은 이름의 다른 것을 해 봄)
            counts = self._language()[1].form_counts(g.get("frame")) if g.get("frame") else {}
            if len(set(cands)) > 1:
                # 이 말투에서 좋아했던 끝 이름일수록(겪은 비율 — 운으로 안 뽑음, 136)
                score = {c: (1 + counts.get(c[len(goal):], 0)) / (2 + sum(counts.values())) for c in sorted(set(cands))}
                if self._wants_output():
                    # 실행해야 하는 부탁: 해 보니 실행되던 끝 이름(.exe 등)일수록 먼저(무엇으로 무엇을 할 수 있는지 겪은 대로)
                    score = {c: s * self._runs_ok(self._tail(c)) for c, s in score.items()}
                env.focus = max(score, key=score.get)
            elif cands and cands[0] != goal:
                # 그 말로 시작하는 게 하나뿐('시계.exe')이면 그걸 마음에 둔다 — 이 말투에서 다른 꼬리만 좋아했던 게 아니면
                tail = cands[0][len(goal):]
                if not counts or counts.get(tail, 0) > 0:
                    env.focus = cands[0]
        else:
            pend = getattr(self, "pending_utterance", None) or {}
            if pend.get("word") and pend.get("source") in self.PERSON_SOURCES:
                env.focus = pend["word"]    # 사람이 말한 것에 눈길이 간 채(같이 보기) — 그 사람과 주고받는 동안
            else:
                env.choose_focus(self._computer_interest(env))

    def _goal_plan(self, avoid=()):
        """부탁받은 걸 찾는 계획: 겪어서 배운 전이로 상상해서, '그 단어 페이지를 보는'
        관측(scr:page + match:yes)에 닿는 길을 고른다. 배운 게 없으면 None(탐색으로 배움).
        avoid: 이번에는 쓰지 않을 행동(늘 하던 길 말고 해 볼 때)."""
        kinds = self._goal_kinds()
        found = []
        depth, width = self._plan_reach()
        for a in ACTIONS:
            if a in avoid:
                continue
            for path in self.imagine_action_sequences(depth=depth, width=width, first_action=a):
                if any(st.get("action") in avoid for st in path["steps"]):
                    continue
                for i, st in enumerate(path["steps"]):
                    after = set(st["after"])
                    if "match:yes" in after and any("scr:" + k in after for k in kinds):
                        steps = path["steps"][:i + 1]
                        score = path["weight"] * self.plan_reliability(steps) * (0.8 ** i)
                        if score > 0:
                            found.append((score, steps))
                        break
        # 몸에 밴 덩어리도 계획의 한 걸음 — 지금 상황(화면·목표 종류)에서 시작하는 덩어리는 그 자체로 목표까지 가는 길
        # (내다보는 깊이보다 길어도). 덩어리로 해서 잘 됐던 만큼 고른다(익힌 순서를 한 단위로 골라 씀 —
        # Graybiel 1998, Botvinick 2008). 자꾸 안 됐던 덩어리·이번에 안 쓸 행동이 낀 덩어리는 빼고.
        g = getattr(self, "current_goal", None) or {}
        here = getattr(getattr(getattr(self, "_env", None), "screen", None), "kind", None)
        gk = self._kinds_for(g)
        for key, ch in self._chunks()["chunks"].items():
            acts = ch["acts"]
            if ch["start"] != here or ch["goal"] != gk or any(a in avoid for a in acts):
                continue
            ok, n = ch["runs"]
            if n >= 4 and ok < 0.5 * n:
                continue
            found.append(((ok + 1) / (n + 2), [{"action": acts[0], "after": [], "chunk": key}]))
        if not found:
            return None
        return max(found, key=lambda f: f[0])[1]          # 가장 잘 되던 덩어리(운으로 안 뽑음 — 136)

    CONTENT_KINDS = ("page", "file", "output")
    # 무엇이 열린 화면(그것 자체가 눈앞에 있음): 내용 화면과 폴더·사전 프로그램 첫 화면·웹 페이지. 찾은 목록(results)·못 찾음
    # (error)·물음 답(answer)·바탕화면(home)은 아님 — 진행기록 144
    OPENED_KINDS = CONTENT_KINDS + ("folder", "dict", "web")

    def _no_progress(self, step):
        """계획한 걸음 뒤의 모습(화면 종류·찾던 것인지)이 지금과 같다 — 그 걸음은 이미 와 있는 자리로 오는 것."""
        key = lambda sig: sorted(str(x) for x in (sig or ()) if str(x).startswith(("scr:", "match:")))
        now = key(getattr(self, "last_signal", None))
        return bool(now) and key(step.get("after")) == now

    def _wants_output(self):
        """이 말투의 부탁은 '실행 결과'를 보여 줘야 하나(겪은 대로): 좋아했던 화면이 실행 결과였거나,
        아직 모르는데 열어서 보여 준 화면(파일·글)이 여러 번 '아니'였으면."""
        g = getattr(self, "current_goal", None) or {}
        if not g.get("frame"):
            return False
        f = self._language()[1]
        kind = f.target_kind(g["frame"])
        if kind is not None:
            return kind == "output"
        out = f.ruled_out(g["frame"])
        return "file" in out or "page" in out

    def _reach_action(self, w):
        """찾던 것에 손을 뻗을 때 한 번 누를지(follow) 두 번 누를지(run): 이런 화면에서 겪어 본 대로 — 해 보니 뭔가
        열리던(화면이 바뀌던) 쪽. 겪은 게 같으면 이 자리에서 덜 해 본 쪽, 그것도 같으면 먼저 한 번 눌러 본다(아이도 눌러
        보고 안 되면 두 번 눌러 본다).
        (전에는 '실행해야 하는 부탁이고 진짜 화면이면 두 번, 아니면 한 번'으로 정해 두었다 — 집이 윈도우처럼 아이콘은 두 번
        눌러야 열리게 바뀌어(2026-12-09) 겪은 대로 고르게 함)"""
        forecasts = self.experience_forecasts()
        effect = self.expected_change(forecasts)
        f, r = effect.get("follow", 1.0), effect.get("run", 1.0)
        if abs(f - r) < 1e-9:
            # 겪은 게 같으면 이 자리에서 덜 해 본 쪽(고르기에서 '같으면 덜 해 본 것'과 같다 — 136). 진행기록 150: 전엔 같으면
            # 늘 한 번 누르기여서, 한 번 누르고 '안 바뀜'을 본 자리에서 두 번 누르기도 '안 바뀜'으로 겪어져 있으면(둘 다 0)
            # 처음 화면의 '메모장.exe'를 150걸음 동안 한 번 누르기만 했다(한 번 누르면 골라지기만 함).
            ef = (forecasts.get("follow") or {}).get("exploration_weight", 0.0)
            er = (forecasts.get("run") or {}).get("exploration_weight", 0.0)
            if abs(ef - er) < 1e-9:
                return "follow"                          # 그것도 같으면(아직 아무것도 모름) 먼저 눌러 본다
            return "follow" if ef > er else "run"
        return "follow" if f > r else "run"


    def _at_no_run_file(self, w):
        """이번 일에서 실행해 봤는데 안 된 파일을 열어 놓은 화면인가."""
        g = getattr(self, "current_goal", None) or {}
        return (w.screen.kind == "file"
                and self._file_name(getattr(w.screen, "source", None)) in (g.get("no_run") or []))

    # ───────────── 해 보니 실행되는 것(무엇으로 무엇을 할 수 있나) ─────────────
    def _runs(self):
        st = getattr(self, "run_state", None)
        if not isinstance(st, dict) or "tails" not in st:
            st = self.run_state = {"tails": {}, "log": []}
        return st

    @staticmethod
    def _file_name(source):
        """화면 출처('file:폴더/시계.txt')에서 파일 이름(끝 이름 포함). 파일 화면이 아니면 None."""
        if isinstance(source, str) and source.startswith("file:"):
            return source.split(":", 1)[1].replace("\\", "/").split("/")[-1] or None
        return None

    @staticmethod
    def _tail(name):
        """이름의 끝 이름('.exe'·'.txt', 없으면 '')."""
        name = str(name or "")
        return "." + name.rsplit(".", 1)[1].lower() if "." in name else ""

    def _runs_ok(self, tail):
        """그 끝 이름의 파일을 실행해 봤을 때 된 정도(겪은 대로, 안 해 봤으면 반반)."""
        ok, bad = self._runs()["tails"].get(tail, [0, 0])
        return (1 + ok) / (2 + ok + bad)

    def _run_note(self, env, action):
        """연 파일을 실행해 봤다: 실행됐나(결과 화면이 떴나)를 파일 이름의 끝(.exe·.txt 등)마다 센다 — 아이도 이것저것
        해 보면서 무엇으로 무엇을 할 수 있는지 배우고(Gibson 1988), 한 번 본 쓰임을 오래 기억한다(Casler·Kelemen 2005).
        하던 일에서 실행이 안 된 파일은 이번엔 다시 실행하지 않고 같은 이름의 다른 것을 해 본다. 전에는 사전에 있는 '시계'
        글 파일(시계.txt)을 열어 놓고 실행을 되풀이하다가 시간이 다 됐다."""
        if action != "run":
            return
        name = self._file_name(getattr(self, "_source_before", None))
        if not name and str(getattr(self, "_node_before", "") or "").split(":", 1)[0] in ("home", "folder"):
            # 집(윈도우처럼): 아이콘을 두 번 눌렀다 — 끝 이름이 있는 파일 아이콘이면 켜졌나를 센다(폴더·인터넷은 빼고)
            pressed = getattr(self, "_pressed_before", None)
            name = pressed if isinstance(pressed, str) and "." in pressed else None
        if not name:
            return
        ran = env.screen.kind == "output" and env.last_effect == "new"
        st = self._runs()
        row = st["tails"].setdefault(self._tail(name), [0, 0])
        row[0 if ran else 1] += 1
        st["log"] = (st["log"] + [{"tick": self.lived, "파일": name, "됨": ran}])[-20:]
        g = self.current_goal or {}
        if not ran and g.get("word") and name.rsplit(".", 1)[0] == g["word"]:
            bad = g.setdefault("no_run", [])
            if name not in bad:
                bad.append(name)
                self._clog(f"⚙ '{name}'을(를) 실행해 봤는데 안 됨 → 같은 이름의 다른 것을 해 봄")

    def _run_view(self):
        st = self._runs()
        return {"끝 이름마다 [실행됨, 안 됨]": {t or "(끝 이름 없음)": list(v) for t, v in sorted(st["tails"].items())},
                "최근": list(st["log"][-6:])}

    def _goal_kinds(self):
        """부탁받은 걸 '보여 준' 것으로 칠 화면: 그 말 틀로 좋은 반응을 받았던 화면(배운 것).
        아직 모르면 내용이 보이는 화면이면 다 해 본다."""
        g = getattr(self, "current_goal", None) or {}
        if g.get("frame"):
            f = self._language()[1]
            quiet = set((g.get("quiet") or {}).get("out") or ())    # 이번 일에서 보여 줘도 반응이 없던 종류
            kind = f.target_kind(g["frame"])
            if kind and kind not in quiet:
                return (kind,)
            # 아직 맞은 적 없으면: 보여 줬다가 여러 번 '아니'였던 화면은 빼고 찾아본다
            left = tuple(k for k in self.CONTENT_KINDS if k not in f.ruled_out(g["frame"]) and k not in quiet)
            if not left:
                left = tuple(k for k in self.CONTENT_KINDS if k not in quiet and k != kind)
            return left or self.CONTENT_KINDS
        return self.CONTENT_KINDS

    def _clog(self, line):
        t = getattr(self, "computer_log_total", 0)
        self.computer_log_total = (t if isinstance(t, int) else len(self.computer_log)) + 1
        self.computer_log.append(f"[{self.lived}] {line}")
        if len(self.computer_log) > 60:
            self.computer_log = self.computer_log[-60:]

    def _finish_goal(self, found, how):
        g = self.current_goal or {}
        if not g.get("word"):
            return
        self._keep_problem(g, found, how)
        if g.get("from") == "hypothesis" and g.get("hypothesis"):
            # 가설을 확인하러 갔던 길: 써 본 방법을 가설에 남긴다(보기용)
            h = self._hypotheses().items.get(g["hypothesis"])
            if h is not None:
                hm = h.setdefault("methods", {})
                for k, v in (g.get("methods") or {}).items():
                    hm[k] = hm.get(k, 0) + v
                h["trips"] = h.get("trips", 0) + 1
        self.goal_history.append({"word": g["word"], "since": g.get("since"), "done": self.lived,
                                  "steps": self.lived - (g.get("since") or self.lived),
                                  "found": found, "how": how, "from": g.get("from")})
        if found:
            c = self._growth()["counts"]
            if g.get("from") in self.PERSON_SOURCES:
                c["person_found"] = c.get("person_found", 0) + 1
                if not g.get("helped"):
                    c["alone_found"] = c.get("alone_found", 0) + 1
            elif g.get("from") in ("self", "hypothesis"):
                c["self_found"] = c.get("self_found", 0) + 1
        self._chunk_end(g, found)
        self._private_outcome(g, found)
        self._step = None
        self._clog(("✅ 찾음: " if found else "⏹ 포기: ") + f"'{g['word']}' ({self.lived - (g.get('since') or self.lived)}걸음, {how})")
        env = getattr(self, "_env", None)
        if env is not None and getattr(env.person, "waiting_for", None) == g["word"]:
            env.person.waiting_for = None
        self.current_goal = {}

    GOAL_PATIENCE = 300   # 이만큼 걸어도 못 찾으면 일단 내려놓는다(사람·스스로 정한 것은 '풀지 못한 것'에 남김)

    PROBLEM_SOURCES = ("human", "self", "retry")

    def _keep_problem(self, g, found, how):
        """끝난 목표: 못 풀었으면 잊지 않고 남기고(사람이 준 것·스스로 정한 것), 풀었으면 어떻게 풀었는지 남긴다."""
        if not isinstance(getattr(self, "open_problems", None), dict):
            self.open_problems = {}
        if not isinstance(getattr(self, "solved_problems", None), list):
            self.solved_problems = []
        word = g["word"]
        methods = dict(g.get("methods") or {})
        old = self.open_problems.get(word)
        if found:
            if old is not None or g.get("from") in ("self", "retry"):
                merged = dict((old or {}).get("methods") or {})
                for k, v in methods.items():
                    merged[k] = merged.get(k, 0) + v
                self.solved_problems.append({"word": word, "how": how, "tries": (old or {}).get("tries", 0) + 1,
                                             "methods": merged, "at": self.lived, "from": (old or {}).get("from", g.get("from"))})
                self.open_problems.pop(word, None)
                self._clog(f"💡 풀었다: '{word}' ({how}, {(old or {}).get('tries', 0) + 1}번째 시도)")
            return
        if g.get("from") not in self.PROBLEM_SOURCES:
            return
        rec = old or {"from": g.get("origin") or g.get("from"), "since": g.get("since"), "tries": 0, "methods": {}}
        rec["tries"] += 1
        for k, v in methods.items():
            rec["methods"][k] = rec["methods"].get(k, 0) + v
        rec["last"], rec["why"] = self.lived, how
        self.open_problems[word] = rec
        self._clog(f"📌 아직 못 풂: '{word}' ({rec['tries']}번 해 봄) — 잊지 않고 나중에 다른 방법으로")

    # 심심함(2026-12-22 사용자가 고름 — 진행기록 138): 할 일이 없는데 새로 아는 게 없는 걸음이 쌓이면 심심해져서, 못 푼 것·
    # 확인할 가설·물었을 때 몰랐던 것·자꾸 마주친 모르는 것 중 가장 궁금한 것 하나를 하러 간다. 전엔 걸음마다 확률(5%·5%·10%·5%)로
    # 꺼냈다. 둘러보며 새로 알아 가는 동안은 하던 대로 둘러본다. 지치거나 하던 일을 놓게 하는 지루함이 아니다 — 할 일이 있을 땐
    # 생기지 않고, 걸음마다 쉬지 않고 행동한다(컴퓨터 강점 '지치지 않음' 그대로 — 재설계안 3-5).
    NO_NEW_AFTER = 10        # 할 일 없이 새로 아는 게 없는 걸음이 이만큼 쌓이면 심심하다 — 정해 둔 값

    def _knowing_size(self):
        """지금까지 안 것의 크기 — 걸음마다 견줘 새로 안 게 있나 본다: 읽은 것, 머릿속 지도(곳·거기서 본 이름·누르면 가는 곳),
        눈길이 가 본 것(마주친 것·궁금해한 것). 들은 말의 짜임(말투)도, 들은 말 속 조각도 치지 않는다 — 같은 이야기를 여러 말로
        들어도 같은 갈래로 들려 익숙해진다. 아기는 같은 소리를 되풀이해 들으면 관심이 줄고, 다른 갈래 소리라야 다시
        늘었다 — 같은 갈래 안에서 조금 다른 소리로는 안 늘었다(Eimas·Siqueland·Jusczyk·Vigorito 1971). 여러 모습의 고양이를
        본 3~4개월 아기는 처음 보는 고양이도 새것으로 보지 않았고 새 갈래만 새것으로 봤다(Quinn·Eimas·Rosenkrantz 1993).
        147에선 말투 수를 쳐서, 148에선 들은 조각 수를 쳐서, 걸음마다 새 낱말을 섞어 길게 말하는 LLM 부모와 지내는 동안
        심심해지지 않아 스스로 잡는 일이 줄었다(148 씨앗 7: 0~250걸음 7번 → 500~775걸음 1번). 새 이야기는 눈길이 새것에
        가면(궁금해한 것이 늘면) 친다(진행기록 149)."""
        mp = self._maps()
        return (len(getattr(self, "read_pages", {}) or {}), len(mp["seen"]),
                sum(len(r) for r in mp["seen"].values()), sum(len(e) for e in mp["edges"].values()),
                len(getattr(self, "curiosity", None) or {}))

    # 이야기에 익숙해짐(진행기록 149): 같은 자극이 되풀이되면 반응이 줄고(익숙해짐), 다른 자극에는 반응이 그대로 있으며, 다른
    # 자극이 오면 줄었던 반응이 다시 는다(Rankin 외 2009 — 익숙해짐의 특징 정리). 2~6개월 아기는 같은 무늬를 되풀이해 보면 점점
    # 덜 보고 새 무늬를 더 봤고(Fantz 1964), 7~8개월 아기는 너무 뻔한 것에서 눈을 뗐다(Kidd·Piantadosi·Aslin 2012). 그래서 사람
    # 말을 들으며 새로 아는 게 없는 차례가 NO_NEW_AFTER번(심심해지는 것과 같은 값) 쌓이면 그 이야기에 익숙해져, 이미 마주쳤거나
    # 읽었거나 들어 본 것은 사람이 또 말해도 눈길이 가지 않는다 — 가리킨 것, 내가 하던 일의 그것, 처음 마주친 것에는 간다.
    # 새로 아는 게 생기면(새 글을 읽음·새 곳·새것에 눈길이 감) 다시 다 새롭다(위 _knowing_size로 견줌). 148에선 늘 아기 말을 받아
    # 주는 LLM 부모가 "실제로, …"로 말을 이으면 눈길이 또 '실제로'로 가서 같은 말을 43번 연달아 했다(씨앗 7).
    def _talk_bored(self):
        """사람 말에 익숙해졌나(위): 새로 아는 게 없이 들은 차례가 NO_NEW_AFTER번 쌓였고 그 뒤로도 새로 안 게 없음."""
        q = getattr(self, "_talk_quiet", None)
        return bool(q) and q[0] >= self.NO_NEW_AFTER and q[1] == self._knowing_size()

    def _note_talk_turn(self):
        """사람 말을 한 차례 들은 뒤: 새로 안 게 없으면 셈을 하나 늘리고, 있으면 처음부터."""
        now = self._knowing_size()
        q = getattr(self, "_talk_quiet", None)
        if q and q[1] == now:
            q[0] += 1
        else:
            self._talk_quiet = [0, now]

    # 같은 낱말에 익숙해짐(진행기록 151): 익숙해짐은 되풀이된 그 자극에 생기고(다른 자극엔 반응이 그대로 — Rankin 외 2009
    # 특징 7), 그 자극이 한동안 없으면 다시 돌아온다(특징 2). 그래서 사람 말에서 같은 낱말에 NO_NEW_AFTER번 연달아 눈길이 가면
    # 그 낱말에 익숙해져, 사람이 또 말해도 그 낱말엔 눈길이 가지 않는다(다른 낱말엔 그대로). 그 낱말이 NO_NEW_AFTER걸음 동안
    # 들리지 않으면 다시 새롭다. 149의 '새로 아는 게 없는 이야기'는 새로 아는 게 하나라도 생기면 처음부터 다시 세서, LLM 부모가
    # 아기를 "미니야"라고 부르며 말을 잇는 동안 아기가 폴더를 둘러보며 새것을 알게 되자 '미니'를 16번 연달아 말했다(150 씨앗 13).
    def _habits(self):
        """익숙해진 낱말 -> 마지막으로 들은 걸음."""
        h = getattr(self, "_habituated", None)
        if not isinstance(h, dict):
            h = self._habituated = {}
        return h

    def _tired_words(self, content, source):
        """지금 익숙한 낱말들(위): 이번 말에도 들리면 익숙한 채, 한동안 안 들렸으면 다시 새로움."""
        if source not in self.PERSON_SOURCES:
            return set()
        h = self._habits()
        for w_ in list(h):
            if self.lived - h[w_] >= self.NO_NEW_AFTER:
                h.pop(w_)                                 # 그동안 안 들렸다: 다시 새로움
            elif w_ in content:
                h[w_] = self.lived                        # 아직 계속 들림: 익숙한 채
        return set(h)

    def _note_attention_run(self, word):
        """사람 말에서 눈길이 간 낱말: 같은 낱말에 연달아 가면 세고, NO_NEW_AFTER번이 되면 그 낱말에 익숙해진다."""
        run = getattr(self, "_attn_run", None)
        if run and run[0] == word:
            run[1] += 1
        else:
            run = self._attn_run = [word, 1]
        if run[1] >= self.NO_NEW_AFTER:
            self._habits()[word] = self.lived
            self._attn_run = None

    def _familiar(self):
        """이미 마주친 것: 마주치거나 궁금해한 것, 읽은 것, 그것에 대해 들은 것."""
        return (set(getattr(self, "curiosity", None) or {}) | set(getattr(self, "read_pages", {}) or {})
                | set(getattr(self, "heard_answers", {}) or {}))

    def _pick_problem(self, env=None):
        """할 일이 없을 때 심심해지면(위) 가장 궁금한 것 하나를 하러 간다. 가장 궁금한 것: 내가 품은 물음(세운 짐작·물었을 때
        몰랐던 것·못 푼 것 — 조금 알면서 모르는 것)이 그냥 자꾸 마주친 낱말보다 더 궁금하고, 그중에도 짐작이 있는 것(반쯤 앎)이
        더 궁금하다(사용자 12-22 고름 — 사람은 조금 아는데 모르는 것을 가장 궁금해함, Kang 외 2009, 진행기록 141). 같은 쪽끼리는
        그 낱말에 대한 궁금함(눈앞에 있으면 더, 많이 읽었거나 물어도 알맹이 없는 대답만 들었으면 덜 — _computer_interest).
        세상이 없으면 마주친 횟수로."""
        now = self._knowing_size()
        quiet = getattr(self, "_no_new", None)       # [새로 아는 게 없던 걸음 수, 그때까지 안 것의 크기]
        if (getattr(self, "current_goal", None) or {}).get("word") or quiet is None or quiet[1] != now:
            self._no_new = [0, now]                  # 할 일이 있거나 새로 안 게 있으면 심심하지 않다
            return
        quiet[0] += 1
        if quiet[0] < self.NO_NEW_AFTER:
            return
        probs = getattr(self, "open_problems", None) or {}
        read = getattr(self, "read_pages", {}) or {}
        cur = getattr(self, "curiosity", None) or {}
        # 해 보고 알아낸 것(풀린 일)은 더는 모르는 것이 아니다 — 어떻게 되는지 헷갈림 없이 본 아이는 새 것으로 옮겨 갔다
        # (Schulz & Bonawitz 2007, 진행기록 144). 읽어서 다 안 것과 같이 꺼낼 거리에서 뺀다.
        solved = {p.get("word") for p in (getattr(self, "solved_problems", None) or []) if isinstance(p, dict)}
        gaps = (getattr(self, "know_state", None) or {}).get("gaps") or {}
        cands = []                                  # (낱말, 할 일, 적을 말) — 품은 물음은 할 일에 'from'이 self가 아니거나 gap
        for w, pr in probs.items():
            if self.lived - pr.get("last", 0) >= REVISIT_GAP:
                cands.append((w, {"word": w, "since": self.lived, "from": "retry", "origin": pr.get("from"),
                                  "methods": {}}, f"🔁 다시 해 보기: '{w}' ({pr.get('tries', 0) + 1}번째)"))
        h = self._hypotheses().to_test(read)
        if h is not None:
            cands.append((h["about"], {"word": h["about"], "since": self.lived, "from": "hypothesis",
                                       "hypothesis": h["id"], "methods": {}}, f"🔬 확인하러 감: {h['claim']}"))
        for w in gaps:
            if w not in read and w not in probs and w not in solved:
                cands.append((w, {"word": w, "since": self.lived, "from": "self", "gap": True, "methods": {}},
                              f"🔎 몰랐던 걸 알아내러 감: '{w}' (물었을 때 몰랐음)"))
        for w, n in cur.items():
            if (isinstance(n, (int, float)) and n >= SELF_GOAL_CURIOSITY and w not in read and w not in probs
                    and w not in gaps and w not in solved):
                cands.append((w, {"word": w, "since": self.lived, "from": "self", "methods": {}},
                              f"🤔 스스로 알아내기로 함: '{w}' ({n}번 마주침)"))
        seen_w = set()                              # 같은 낱말이 둘 이상이면 먼저 적은 것(다시 해 보기 → 가설 → 몰랐던 것 → 마주친 것)
        cands = [c for c in cands if not (c[0] in seen_w or seen_w.add(c[0]))]
        if not cands:
            return                                  # 꺼낼 게 없으면 심심한 채 둘러본다
        interest = self._computer_interest(env) if getattr(env, "screen", None) is not None else None
        pull = (lambda w: interest(w)) if interest else (lambda w: float(cur.get(w, 0) or 0))
        # 얼마나 알면서 모르나: 세운 짐작(어느 쪽일 거라고 반쯤 앎) 2, 몰랐던 것·못 푼 것(모른다는 걸 앎) 1, 그냥 자꾸 마주친 것 0.
        # 읽어서 다 안 것은 꺼낼 거리에서 이미 빠짐 — 조금 아는데 모르는 것일수록 더 궁금하다(Kang 외 2009의 거꾸로 U).
        knowing = lambda g: 2 if g.get("from") == "hypothesis" else (1 if g.get("from") == "retry" or g.get("gap") else 0)
        w, goal, msg = max(cands, key=lambda c: (knowing(c[1]), pull(c[0]), c[0]))
        self.current_goal = goal
        self._no_new = [0, now]
        self._clog(msg + " — 심심해서")

    CONCEPT_REBUILD = 5      # 새로 읽은 페이지가 이만큼 쌓이면 다시 묶어 본다
    HYPO_PER_REBUILD = 5     # 다시 묶을 때 새로 세우는 구성원 가설 수

    def _concepts(self):
        c = getattr(self, "_concept_mem", None)
        if c is None:
            import concepts
            c = concepts.ConceptMemory()
            st = getattr(self, "concept_state", None) or {}
            c.restore(st)
            self._concept_pages = st.get("pages_since", 0)
            self._concept_mem = c
        return c

    def _hypotheses(self):
        h = getattr(self, "_hypo_book", None)
        if h is None:
            import hypotheses
            h = hypotheses.HypothesisBook()
            h.restore(getattr(self, "hypothesis_state", None) or {})
            self._hypo_book = h
        return h

    def _group_view(self, word):
        c = self._concepts()
        gid, g = c.group_of(word)
        if gid:
            return {"무리": gid, "이름 후보": g.get("name"), "같이 가진 것": g.get("shared")[:5], "같은 무리": g["members"][:8]}
        gid, score = c.guess(word)
        if gid:
            return {"짐작(확인 안 함)": gid, "이름 후보": c.label(gid), "닮은 정도": score}
        return None

    def _think_in_groups(self, title, text, tick):
        """처음 읽은 글: 쓰임·설명을 세고, 걸린 가설을 확인하고, 쌓이면 다시 묶어 새 가설을 세운다."""
        try:
            morph, _ = self._language()
            c, hb = self._concepts(), self._hypotheses()
            segs = morph.segments(text)
            for sent in re.split(r"[.!?]\s*", text):
                if sent.strip():
                    c.observe_sentence(morph.segments(sent))
            c.observe_description(title, segs)
            for h in hb.check(title, segs, c, "읽어서", tick):
                self._clog(f"🔬 가설 확인: {h['claim']} → {h['status']} (읽어서)")
                self._why_after_wrong(h)
            self._concept_pages = getattr(self, "_concept_pages", 0) + 1
            if self._concept_pages >= self.CONCEPT_REBUILD:
                self._concept_pages = 0
                self._regroup(tick)
        except Exception as e:
            self._clog(f"⚠ 묶어 생각하기 중 오류: {type(e).__name__}: {e}")

    def _regroup(self, tick):
        c, hb = self._concepts(), self._hypotheses()
        groups = c.rebuild()
        for gid, g in groups.items():
            if len(g["members"]) >= 3 and g.get("shared"):
                h = hb.propose_shared(gid, c.label(gid), g["shared"][0], g["members"], tick)
                if h:
                    self._clog(f"💭 가설: {h['claim']}")
        read = getattr(self, "read_pages", {})
        cur = getattr(self, "curiosity", {}) or {}
        made = 0
        for w, _n in sorted(cur.items(), key=lambda x: -(x[1] if isinstance(x[1], (int, float)) else 0)):
            if made >= self.HYPO_PER_REBUILD:
                break
            if w in read or w in c.member_of:
                continue
            gid, score = c.guess(w)
            if gid:
                h = hb.propose_member(w, gid, c.label(gid), score, tick)
                if h:
                    made += 1
                    self._clog(f"💭 가설: {h['claim']} — {h['why']}")

    def _hear_for_hypotheses(self, word, text, tick):
        """사람에게 들은 말로도 가설을 확인한다."""
        if self._empty_reply(text):
            return
        morph, _ = self._language()
        for h in self._hypotheses().check(word, morph.segments(text), self._concepts(), "물어서", tick):
            self._clog(f"🔬 가설 확인: {h['claim']} → {h['status']} (물어서)")
            self._why_after_wrong(h)

    # ───────────── 손: 글자 치기(다시 짜기 ⑤, 2026-12-14 사용자 "손 쪽만 먼저") ─────────────
    # 사람 아이는 18개월에 끄적이고, 글자는 한참 뒤에 쓴다. 아기도 처음엔 어느 글쇠가 무슨 글자인지 모른다: 마음에 둔 말이
    # 있어도 모르는 글자는 아무 글쇠나 누르고(끄적이기), 누른 뒤 화면에 나온 글자를 보며 그 글쇠를 익힌다. 익힌 글자로 된
    # 말만 제대로 쳐진다. 익힌 건 잊지 않는다(컴퓨터 강점 — 안 잊음). 말하기(묻기)는 이 손을 거치지 않는다(따로 — ③ 쪽).
    def _known_keys(self):
        """글자 → 그 글자가 나온 글쇠(가장 많이 나온 것)."""
        best = {}
        for key, seen in (getattr(self, "hand_state", None) or {}).items():
            if not seen:
                continue
            ch = max(sorted(seen), key=seen.get)
            if ch not in best or seen[ch] > best[ch][1]:
                best[ch] = (key, seen[ch])
        return {ch: k for ch, (k, _) in best.items()}

    def _hand_keys_for(self, word, env):
        """이번 글자 치기에 누를 글쇠들. 마음에 둔 말이 있으면 그 글자들을 치려 하고(아는 글자는 그 글쇠, 모르면 아무 글쇠),
        없으면 끄적인다."""
        keys = list(env.keyboard_keys()) if hasattr(env, "keyboard_keys") else []
        if not keys:
            return None
        import computer_world as cw
        r = getattr(self, "_hand_rng", None)
        if r is None:       # 손의 난수는 따로(다른 걸음의 난수 흐름을 안 바꾸게)
            r = self._hand_rng = random.Random(hash(random.getstate()) + 5)
        if not word:
            return [r.choice(keys) for _ in range(r.randint(1, SCRIBBLE_MAX))]
        known = self._known_keys()
        return [known.get(ch) or r.choice(keys) for ch in cw.jamo_seq(word)]

    def _learn_hand(self, env, word):
        """누른 글쇠와 화면에 나온 글자를 맞춰 본다(글쇠 하나에 글자 하나가 나옴을 본다)."""
        typed = getattr(env, "last_typed", None)
        if not typed:
            return
        import computer_world as cw
        keys, came = typed.get("keys") or [], cw.jamo_seq(typed.get("text") or "")
        if len(keys) != len(came):
            return
        hs = self.hand_state if isinstance(getattr(self, "hand_state", None), dict) else {}
        self.hand_state = hs
        for k, ch in zip(keys, came):
            seen = hs.setdefault(k, {})
            seen[ch] = seen.get(ch, 0) + 1
        text = (typed.get("text") or "").strip()
        if word:
            self._clog(f"⌨ '{word}' 치려 함 → '{text}'" + (" (그대로 나옴)" if text == word else ""))
        else:
            self._clog(f"⌨ 끄적임 → '{text}'")

    def _imitation(self):
        im = getattr(self, "_imit", None)
        if im is None:
            import person_watch
            im = person_watch.Imitation()
            im.restore(getattr(self, "imitation_state", None) or {})
            self._imit = im
        return im

    def _see_person(self, env, tick):
        """사람이 한 것을 본다: 따라 하기 위해 기억하고, 사람이 누른 말·친 말은 아기도 궁금해한다(같이 보기)."""
        steps = getattr(env, "person_steps", None) or []
        if not steps:
            return
        im = self._imitation()
        morph, _ = self._language()
        for st in steps:
            im.observe(st)
            if st.get("do") == "type":
                # 친 말은 스스로 배운 단어 나누기로(조사 떼기)
                looked = [morph.split(x)[0] or x for x in re.split(r"\s+", st.get("text") or "") if x][:6]
            else:
                looked = [st["word"]] if st.get("word") else []     # 누른 것은 그 이름 그대로
            self._person_here(tick, looked)            # 사람이 컴퓨터를 만지고 있다(곁에 있음), 누른 것은 같이 보는 것
            for word in looked:
                if word not in getattr(self, "read_pages", {}):
                    self._wonder(word)
            what = st.get("word") or st.get("text") or st.get("keys") or ""
            self._clog(f"👀 사람이 함: {st.get('do')} '{str(what)[:30]}' ({st.get('app')})")

    def _imitate(self, w, action, planned_steps, plan_origin):
        """사람이 이 프로그램에서 하던 것 중 내가 아직 따라 해 본 적 없는 것이 지금 할 수 있으면 해 본다(새로움 — 전엔 30%
        확률로, 진행기록 138). 한 번 해 본 것은 그 뒤로 내 겪음(계획·몸에 밴 덩어리)으로 고른다."""
        if not hasattr(w, "person_steps"):
            return action, planned_steps, plan_origin
        import person_watch
        im = self._imitation()
        vis = [w.screen.resolve(t) or t for t in w.screen.visible()]
        tried = {k for k, n in im.tried.items() if n > 0}
        sug = im.suggest(person_watch.app_of(w.screen.title), vis, im.last_key, skip=tried)
        if sug is None:
            return action, planned_steps, plan_origin
        act, what, _n = sug
        if act in ("follow", "run", "search") and what:
            w.focus = what
        self._imitating = f"{act}|{what}"
        self._clog(f"🪞 따라 해 봄: {act} '{what[:30]}'")
        return act, [], "unplanned"

    def _recall(self):
        rc = getattr(self, "_recall_mem", None)
        if rc is None:
            import recall_practice
            rc = recall_practice.RecallPractice(random.Random(self.lived + 41))
            rc.restore(getattr(self, "recall_state", None) or {})
            self._recall_mem = rc
        return rc

    SLEEP_AFTER = 1500       # 다 자라면 이만큼 깨어 있다가 잔다(걸음, 가장 긴 것). 사람이 부탁한 걸 하는 중이면 미룬다.
    # 나이(살아온 걸음)에 따라 한 번에 깨어 있는 걸음(어릴수록 자주 잔다 — 2026-12-08 사용자: 이정표 단계 대신 나이로).
    # 자랄수록 잠이 줄고 낮잠도 사라진다는 방향은 연구(NSF 2015: 신생아 하루 14~17시간 → 어른 7~9시간)에서 왔고,
    # 숫자 자체는 정해 둔 값(예전에 단계마다 쓰던 값을, 단계가 오르던 빠르기에 맞춰 살아온 걸음 200마다 하나씩).
    SLEEP_BY_AGE = (250, 350, 500, 700, 900, 1100, 1300, 1500)
    AWAKE_AGE_STEP = 200

    def _awake_span(self, age=None):
        """그 나이(살아온 걸음 — 주지 않으면 지금)에 한 번에 깨어 있는 걸음. SLEEP_AFTER보다 길지는 않음."""
        spans = self.SLEEP_BY_AGE
        i = int(((self.lived if age is None else age) or 0) // self.AWAKE_AGE_STEP)
        return min(self.SLEEP_AFTER, spans[max(0, min(i, len(spans) - 1))])

    # 한 번 깨어 있는 길이는 깬 때의 나이로(진행기록 172): 지금 나이로 재면, 깨어 있는 동안 나이가 같이 늘어 깨어 있어야 할 걸음이
    # 앞서 달아났다 — 350걸음에 처음 자고 나서 1850걸음까지 1500걸음을 한 번도 안 잠(나이 350에 맞는 깨어 있는 걸음은 350인데
    # 700걸음엔 700, 1100걸음엔 1100… 으로 늘어남; 168·171 이어 살기 씨앗 13: 3500걸음에 잠 세 번 — 350·1850·3350). 사람 아이의
    # 한 번 깨어 있는 동안은 나이가 거의 안 바뀐다. 그래서 깨어 있을 걸음은 깬 때의 나이로 정한다(어릴수록 자주 — 2026-12-08 사용자).
    def _maybe_sleep(self, tick):
        st = getattr(self, "sleep_state", None)
        if not isinstance(st, dict) or not st:
            st = self.sleep_state = {"last": tick, "count": 0, "log": []}
        if (self.current_goal or {}).get("from") in self.PERSON_SOURCES:
            return None
        woke = st.get("last", tick)
        if tick - woke >= self._awake_span(woke):
            return self._sleep(tick)
        return None

    def _sleep(self, tick):
        """잠: 깨어 있는 동안 겪은 것을 다시 돌려 본다.
        - 깨어 있는 동안 읽은 것을 굳힌다(흐려지지는 않고 세기만 붙음).
        - 단어 나누기가 늘었으면 예전에 읽은 글도 다시 나눠 뜻을 정리한다.
        - 다시 묶어 보고(묶어서 생각하기) 새 가설을 세운다."""
        st = getattr(self, "sleep_state", None)
        if not isinstance(st, dict) or not st:
            st = self.sleep_state = {"last": tick, "count": 0, "log": []}
        since = st.get("last", 0)
        firmed = self._recall().consolidate(since, tick)
        try:
            self._language()
            self._semantic_fresh()
        except Exception:
            pass
        groups_before = len(self._concepts().groups)
        try:
            self._regroup(tick)
        except Exception as e:
            self._clog(f"⚠ 잠 중 묶기 오류: {type(e).__name__}")
        rec = {"tick": tick, "깨어 있던 걸음": tick - since, "단계": int((getattr(self, "milestone_state", None) or {}).get("stage") or 0),
               "굳힌 것": len(firmed),
               "무리": len(self._concepts().groups), "새 무리": max(0, len(self._concepts().groups) - groups_before)}
        st["log"] = (st.get("log", []) + [rec])[-30:]
        st["count"] = st.get("count", 0) + 1
        st["last"] = tick
        self._clog(f"😴 잠: 깨어 있던 {rec['깨어 있던 걸음']}걸음 동안 겪은 것 {len(firmed)}개를 다시 돌려 봄"
                   f"(그날 읽은 것 굳힘), 다시 묶기")
        return rec

    SURPRISE_AT = 0.5        # 이만큼 자신 있던 예측이 틀리면 '놀람'
    PERSON_SOURCES = ("human", "simulation", "ollama")   # 사람(진짜 사람·시뮬 사람·부모 자리의 올라마)
    SURPRISE_EXTRA = 2       # 놀란 일은 이만큼 더 세게 배운다(겪은 횟수에 더함)

    def _notice_surprise(self, w, action, forecast, agreement, actual, key):
        """놀람: 자신 있던 예측이 크게 틀렸다. 그 일을 더 세게 배우고, 다시 가서 또 그런지 시험해 본다
        (아기는 예상을 어긴 물건을 더 잘 배우고 더 만져 본다 — Stahl & Feigenson 2015)."""
        alts = forecast.get("alternatives") or []
        if not alts or agreement is None:
            return None
        conf = max(a["weight"] for a in alts)
        surprise = conf * (1.0 - agreement)
        if surprise < self.SURPRISE_AT:
            return None
        if key is not None:
            self.memory[key][actual] += self.SURPRISE_EXTRA          # 더 세게 배운다
        st = getattr(self, "surprise_state", None)
        if not isinstance(st, dict) or not st:
            st = self.surprise_state = {"log": [], "count": 0}
        where, focus = getattr(self, "_where_before", (None, None))
        rec = {"tick": self.lived, "어디서": where, "무엇에": focus, "행동": action, "놀란 정도": round(surprise, 2),
               "예상": list(alts[0]["signal"]), "실제": list(actual), "다시 해 봄": None}
        st["log"] = (st.get("log", []) + [rec])[-30:]
        st["count"] = st.get("count", 0) + 1
        self._clog(f"😮 놀람: '{where}'에서 {action}{'(' + str(focus) + ')' if focus else ''} — 예상과 다름({rec['놀란 정도']})")
        self._feel(min(1.0, surprise), "놀람")
        frames = self._why_frames()
        about = focus or where
        if frames and about:
            self._why_next = {"word": about, "frame": frames[0], "record": len(st["log"]) - 1}
        g = getattr(self, "current_goal", None) or {}
        rt = getattr(self, "_retest", None)
        # 지금 이 걸음이 바로 그 '다시 해 보기'였다: 결과가 또 놀라워도 다시 해 보기를 새로 세우지 않는다 — 그 결과는
        # 다시 해 본 결과('이번엔 달랐음')로 적힌다(전엔 새로 세운 다시 해 보기가 하던 것을 덮어 결과가 안 적혔다)
        retesting = bool(rt and rt.get("armed") and rt.get("where") == where and rt.get("redo") == action)
        if where and g.get("from") not in self.PERSON_SOURCES and not retesting:
            # 놀란 그 자리에서 바로 다시 해 본다(아기가 이상하게 움직인 물건을 그 자리에서 두드려 보듯).
            # 자리를 떠나면 그만둔다(찾아다니지 않음).
            self._retest = {"where": where, "focus": focus, "redo": action, "expect": list(actual),
                            "record": len(st["log"]) - 1, "tick": self.lived, "armed": False}
        return rec

    def _surprise_retest(self, env, action):
        """놀란 자리에서 그때 한 걸 다시 해 봤으면: 또 그랬는지 기록한다. 자리를 떠났거나 오래되면 그만둔다."""
        rt = getattr(self, "_retest", None)
        if not rt:
            return False
        if not rt.get("armed"):
            rt["armed"] = True         # 놀란 그 걸음은 빼고, 다음 걸음부터
            return False
        where, focus = getattr(self, "_where_before", (None, None))
        if where != rt["where"] or action != rt["redo"]:
            if self.lived - rt["tick"] > 3:
                self._retest = None
            return False
        again = set(env.observation()) == set(rt.get("expect") or ())
        st = getattr(self, "surprise_state", None) or {}
        i = rt.get("record")
        if isinstance(i, int) and 0 <= i < len(st.get("log", [])):
            st["log"][i]["다시 해 봄"] = "또 그랬음" if again else "이번엔 달랐음"
        self._clog(f"🔬 놀란 것 다시 해 봄: '{where}'에서 {action} → {'또 그랬음(진짜 그런 것)' if again else '이번엔 달랐음'}")
        self._retest = None
        return True

    LP_WEIGHT = 2.0          # 배움이 느는 곳의 말에 더 끌리는 정도

    def _lp(self):
        m = getattr(self, "_lp_mem", None)
        if m is None:
            import learning_progress
            m = learning_progress.LearningProgress()
            m.restore(getattr(self, "lp_state", None) or {})
            self._lp_mem = m
        return m

    def _region_of(self, word):
        """말이 속한 곳: 묶어 생각한 무리(있으면)."""
        if not word:
            return None
        c = self._concepts()
        gid = c.member_of.get(word)
        return f"무리:{c.label(gid)}" if gid else None

    WHY_SHAPE = 0.6          # 답이 설명의 이만큼보다 적게(일부만) 오던 말투 = 까닭을 묻는 말투(겪어서 앎)

    def _note_answer_shape(self, frame, word, text):
        """이 말투로 물었을 때(또는 물어 왔을 때) 오간 답이 내가 읽은 설명의 얼마만큼이었나."""
        page = (getattr(self, "read_pages", {}) or {}).get(word) or {}
        if not frame or self._empty_reply(text) or not page.get("text"):
            return
        m, _ = self._language()
        whole = {x for x in m.segments(page["text"]) if x and not x.startswith("~")}
        got = {x for x in m.segments(text) if x and not x.startswith("~")}
        if not whole:
            return
        if not isinstance(getattr(self, "frame_shapes", None), dict):
            self.frame_shapes = {}
        row = self.frame_shapes.setdefault(frame, [])
        row.append(round(len(whole & got) / len(whole), 2))
        del row[:-20]

    def _why_frames(self):
        """까닭을 묻는 말투(배운 것): 답이 설명의 일부만 오던 질문 말투. 많이 겪은 순."""
        asked = set(self._usable_question_frames())     # 물음꼴로 들었고 그 조각을 말할 수 있는 틀(진행기록 135)
        out = []
        for fr, row in (getattr(self, "frame_shapes", None) or {}).items():
            if fr in asked and len(row) >= 2 and sum(row) / len(row) < self.WHY_SHAPE:
                out.append((len(row), fr))
        return [fr for _, fr in sorted(out, reverse=True)]

    def _why_after_wrong(self, h):
        """짐작(가설)이 틀렸으면, 까닭을 묻는 말투를 배웠을 때 사람에게 까닭을 묻는다."""
        if h.get("status") not in ("틀렸음", "틀린 것 같음") or getattr(self, "_why_next", None):
            return
        frames = self._why_frames()
        about = h.get("about") if h.get("kind") == "member" else None
        if frames and about:
            self._why_next = {"word": about, "frame": frames[0], "hypothesis": h["id"]}

    def _heard_why(self, word, text):
        """'왜'로 물은 것의 대답: 놀란 기록에 까닭으로 남긴다."""
        why = getattr(self, "_why_asking", None)
        if not why or why.get("word") != word:
            return
        self._why_asking = None
        if why.get("hypothesis"):
            h = self._hypotheses().items.get(why["hypothesis"])
            if h is not None and text not in (None, "응?"):
                h["까닭(물어서 들은 것)"] = text
            self._clog(f"🙋 틀린 짐작의 까닭을 물어봄: '{word}' → {str(text)[:40]}")
            return
        st = getattr(self, "surprise_state", None) or {}
        i = why.get("record")
        if isinstance(i, int) and 0 <= i < len(st.get("log", [])) and text not in (None, "응?"):
            st["log"][i]["까닭(물어서 들은 것)"] = text
        self._clog(f"🙋 까닭을 물어봄: '{word}' → {str(text)[:40]}")

    EMO_TONE = 0.8           # 칭찬·꾸중(사람 목소리의 좋음/아님)에 마음이 움직이는 정도
    # (사람이 알려 주면 0.4만큼 마음이 움직이던 것은 뺌 — 알려 주는 건 타고난 신호가 아님. 사람과 함께 익히면 더 세게
    #  기억하는 건 _social_boost로 그대로. 진행기록 139)
    EMO_LOG_AT = 0.6         # 이만큼 넘게 움직이면 기록에 적는다

    def _feel(self, arousal, why):
        """마음이 크게 움직였다: 바로 전에 익힌 것들을 더 세게 기억한다(가까울수록 더)."""
        changed = self._recall().feel(self.lived, arousal, why)
        st = getattr(self, "emotion_state", None)
        if not isinstance(st, dict) or not st:
            st = self.emotion_state = {"count": 0, "log": []}
        st["count"] = st.get("count", 0) + 1
        if arousal >= self.EMO_LOG_AT or changed:
            rec = {"tick": self.lived, "왜": why, "정도": round(float(arousal), 2),
                   "더 세게 기억한 것": [w for w, _, _ in changed][:6]}
            st["log"] = (st.get("log", []) + [rec])[-40:]
            if changed and arousal >= self.EMO_LOG_AT:
                self._clog(f"💓 마음이 움직임({why}): 방금 익힌 {', '.join(repr(w) for w, _, _ in changed[:3])} 더 세게 기억")
        return changed

    def _after_computer_step(self, env, action):
        """한 걸음 뒤: 본 단어, 읽은 페이지, 들은 말, 사람의 부탁을 기억에 넣는다."""
        tick = self.lived
        learned_now = None                      # 이번 걸음에 처음 알게 된 것(읽음·물어서 들음)
        if not isinstance(getattr(self, "grounding", None), dict):
            self.grounding = {}
        if not isinstance(getattr(self, "curiosity", None), dict):
            self.curiosity = {}
        vocab = getattr(env.source, "vocab", set())
        visible = env.screen.visible() if env.last_effect in ("new", "more") else []
        morph, _frames = self._language()
        # 화면의 낱말 가운데 들을 때 바탕으로 들리는 것(174·176)은 보여도 궁금해지지 않는다(진행기록 177): 17개월 아기는 훨씬
        # 자주 나온 낱말이 아니라 드문 낱말을 물건 이름으로 삼았다(Hochmann·Endress·Mehler 2010 — 초록·요약). 전엔 뜻풀이마다
        # 나오는 '것'이 보일 때마다 궁금함이 늘어 스스로 '것'을 물었다(잰 것 173 보탬 2·176, 씨앗 13의 462걸음).
        seen_words = [env.screen.resolve(t_) or morph.split(t_)[0] for t_ in visible]
        plain = self._background_pieces(seen_words, seen_words) if seen_words else set()
        for token in visible:
            # 누를 수 있는 글자면 링크 이름, 아니면 스스로 배운 단어 나누기로 앞부분
            word = env.screen.resolve(token) or morph.split(token)[0]
            g = self.grounding.setdefault(word, {"본적": 0, "들은적": 0, "글자로만": 0, "기분합": 0.0, "기분n": 0})
            g["글자로만"] = g.get("글자로만", 0) + 1
            if (env.screen.resolve(token) or word in vocab) and word not in self.read_pages and word not in plain:
                self._wonder(word)
        if env.screen.kind == "folder" and env.last_effect == "new" and env.screen.title:
            # 폴더를 열어 봤다: 안에 뭐가 있는지 봤으니 그만큼 덜 궁금하다(읽은 것처럼)
            g = self.grounding.setdefault(env.screen.title, {"본적": 0, "들은적": 0, "글자로만": 0, "기분합": 0.0, "기분n": 0})
            g["열어봄"] = g.get("열어봄", 0) + 1
            self.curiosity.pop(env.screen.title, None)
        read = env.last_read
        if (read and read["kind"] in ("page", "file", "output", "screen") and read.get("first_chunk")
                and (read.get("text") or "").strip()):          # 읽을 글이 없는 파일(프로그램 등)은 읽은 것으로 치지 않음
            title, text = read["title"], read.get("text") or ""
            rp = self.read_pages.setdefault(title, {"text": text, "source": read.get("source"),
                                                    "times": 0, "first_tick": tick})
            rp["times"] += 1
            rp["last_tick"] = tick
            boost = self._social_boost(title, tick)     # 사람과 함께면 더 세게(사람이 말한 그것이면 더)
            if rp["times"] == 1:
                self._recall().learned(title, tick, boost)     # 처음 읽음: 기억 세기 시작
            else:
                self._recall().reread(title, tick, boost)      # 다시 읽음: 조금 세짐
            if rp["times"] == 1:
                learned_now = title
                morph.observe(text)          # 읽은 글로 말 조각을 배운다
                for sent in re.split(r"[.!?]\s*", text):
                    if sent.strip():
                        self._speech.observe(morph.segments(sent))
                rel = self.relations.setdefault(title, []) if isinstance(getattr(self, "relations", None), dict) else None
                if rel is None:
                    self.relations = {title: []}
                    rel = self.relations[title]
                for link in sorted(env.screen.links):
                    if link not in rel:
                        rel.append(link)
                # 뜻은 패턴으로 뽑지 않고, 읽은 말들이 어떻게 함께 나오는지로 배운다
                self._semantic.remember_text(title, text)
                self._semantic.observe_page(title, morph.segments(text))
                self._think_in_groups(title, text, tick)
                self.curiosity.pop(title, None)
                self._close_gap(title)
                self.explored.add(title)
                if read["kind"] == "page":
                    self._look_and_listen(title, tick)
                self._clog(f"📖 '{title}' 읽음 — {text[:40]}")
            for a in self.heard_answers.get(title, []):
                if not self._empty_reply(a.get("text")):
                    a["matches_reading"] = (a["text"] == text)
        elif (read and read["kind"] == "answer" and read.get("first_chunk") and getattr(env, "last_answer", None)
              and env.last_answer.get("waiting")):
            # 진짜 사람에게 물었다: 대답은 사람이 화면에서 할 때 듣는다(answer_question)
            ans = env.last_answer
            if not isinstance(getattr(self, "open_questions", None), dict):
                self.open_questions = {}
            self.open_questions[ans.get("word") or read["title"]] = {
                "asked": ans.get("asked"), "frame": getattr(self, "_asked_frame", None), "tick": tick,
                "said_self": getattr(self, "_said_self", None)}   # 스스로 쳐서 물은 말이면 대답이 올 때 통했나 배움(146)
            self._said_self = None
            self._clog(f"❓ '{ans.get('asked')}' 물어봄 — 사람 대답 기다림")
        elif (read and read["kind"] == "answer" and read.get("first_chunk") and getattr(env, "last_answer", None)
              and env.last_answer.get("nobody")):
            self._clog(f"🙊 '{env.last_answer.get('word')}' 물었는데 아무도 없어 대답이 없음")
        elif read and read["kind"] == "answer" and read.get("first_chunk") and getattr(env, "last_answer", None):
            # '뒤로'로 예전 대답 화면에 돌아간 건 새로 들은 게 아니다
            ans = env.last_answer
            word = ans.get("word") or read["title"]
            self._person_here(tick, [word])                 # 물었더니 사람이 대답했다(사람이 곁에 있음)
            rec = {"text": ans.get("text"), "tick": tick, "from": ans.get("who") or getattr(env.person, "kind", None),
                   "how": "대답"}                   # 물어서 들은 말(사람이 그냥 한 말·알려 준 말과 가려서 겪는다)
            page = self.read_pages.get(word)
            if page and not self._empty_reply(rec["text"]):
                rec["matches_reading"] = (rec["text"] == page.get("text"))
            self.heard_answers.setdefault(word, []).append(rec)
            if rec["text"]:
                m_, f_ = self._language()
                f_.hear_units(m_.segments(str(rec["text"])))   # 대답도 사람 말 — '몰라'도 여기서 들음(진행기록 135)
                f_.hear_in(m_.segments(str(rec["text"])), word)   # 물은 그것에 대한 이야기에서 들음(174)
                # 대답 속 물음꼴도 들은 물음이다("빨래.txt?", "셋째라고?" — 되묻는 대답): 물음 틀을 익힘(173 보탬 2).
                # 전엔 그냥 한 말에서만 세어, 500걸음 동안 들은 물음 마디 10개 중 대답에 든 7개를 안 셈(잰 것 173).
                for fr_ in self._question_frames_in(rec["text"], word):
                    f_.note_question(fr_)
            # 내가 물은 말투를 사람이 알아들었나(못 알아들으면 갸웃하는 반응 — 타고난 신호처럼 본다).
            # 알아듣고 '몰라'라고 한 건 말투는 통한 것이다.
            answered = bool(ans.get("understood"))
            self._language()[1].learn_ask(getattr(self, "_asked_frame", None), answered)
            if getattr(self, "_said_self", None):
                self._language()[1].update(self.SELF_TALK, self._said_self, answered, tick,
                                           count_try=False)   # 스스로 한 말이 통했나(들은 말에 한 대답으로는 안 셈 — 진행기록 145)
                self._said_self = None
            rec["asked"] = ans.get("asked")
            rec["understood"] = answered
            if answered and not self._empty_reply(rec["text"]):
                learned_now = word
                self._note_shared(ans.get("asked"), word, rec["from"])   # 알아듣고 알맹이 있게 대답함: 둘이 아는 것(156)
            if ans.get("recast"):
                self._hear_recast(ans["recast"], word)
            if answered:
                self._hear_for_hypotheses(word, rec["text"], tick)
                self._note_answer_shape(getattr(self, "_asked_frame", None), word, rec["text"])
            self._heard_why(word, rec["text"])
            self._clog(f"👂 '{word}' 물어봄 — 들은 말: {str(rec['text'])[:40]}")
            g = self.current_goal or {}
            # 스스로 궁금해서 하던 일·가설을 확인하러 간 일은 물어서 알맹이 있는 대답을 들었으면 한 것이다(가설은 바로 위에서 그
            # 대답으로 확인함). 아이는 모르는 게 생기면 물어서 필요한 걸 얻고, 얻은 걸로 문제를 풀었다 — 알맹이 있는 대답을 못
            # 들으면 계속 물었다(Chouinard 2007). 사람은 많은 것을 남의 말로 배운다(Harris·Koenig·Corriveau·Jaswal 2018).
            # 전엔 가설 확인 일은 빼서, 시작 찾기 칸에 치면 이름이 같은 폴더가 열리는 '수'를 150걸음 동안 못 끝내고 그 사이
            # '수'를 23번 물어 대답을 들었다(진행기록 151 잰 것 — 진행기록 152).
            if (g.get("word") == word and g.get("from") in ("self", "retry", "hypothesis") and answered
                    and not self._empty_reply(rec["text"])):
                self._finish_goal(True, "물어서 들음")
        self._see_person(env, tick)
        if getattr(env, "last_demo", None):
            self._watch_demo(env, env.last_demo)
        if getattr(self, "_imitating", None):
            self._imitation().result(self._imitating, env.last_effect in ("new", "more"))
            self._imitating = None
        for info in getattr(env, "guard_events", None) or []:
            line = f"🛡 내려받은 파일 '{info.get('name')}': {info.get('verdict')}" + (f" ({info.get('why')})" if info.get("why") else "")
            self._clog(line)
            if info.get("verdict") not in ("깨끗",):
                print(line)
        ev = env.last_event
        if ev:
            kind = ev.get("type")
            if kind == "utter" and ev.get("demo_done"):
                self._demo_done(env, ev)                      # 사람이 해 보인 것이 끝났다('이렇게 하는 거야')
            elif kind == "utter":
                self._hear_utterance(ev.get("text", ""), getattr(env.person, "kind", None), env, point=ev.get("point"))
            elif kind == "tone":
                self._hear_tone(ev.get("text", ""), bool(ev.get("good")))
                if ev.get("expand"):
                    # '맞아·아니야'에 이어 한 말도 그냥 사람 말로 듣는다 — 무엇에 대한 말인지는 방금 끝난 이야기로(진행기록 142)
                    self._hear_utterance(ev["expand"], getattr(env.person, "kind", None), env)
            elif kind == "teach":
                if ev.get("demo_done"):
                    self._demo_done(env, ev, end=False)       # 같이 찾아서 그 글을 보여 주며 알려 줌
                # 알려 주는 말도 그냥 사람 말로 듣는다. 가짜 부모가 붙이는 '알려 줌' 표시와 그 낱말은 안 쓴다 — 실제 부모 자리
                # (사용자·올라마)는 말만 보낸다(진행기록 142).
                self._hear_utterance(ev.get("text", ""), getattr(env.person, "kind", None), env, point=ev.get("point"))
            elif kind in ("thanks", "knew", "away", "back"):
                self._clog(f"👂 사람: {ev.get('text', '')}")   # 그 말에 무엇을 할지는 정해 두지 않음(들은 것으로만)
        self._run_note(env, action)                   # 연 파일을 실행해 봤으면 됐나
        pend = getattr(self, "pending_utterance", None) or {}
        if pend and tick - pend.get("tick", tick) >= self.UTTERANCE_PATIENCE:
            # 반응이 끝내 없었다: 해 본 것이 맞았는지 모른 채 끝 → 맞지 않았던 것으로 배운다('그냥'은 모름으로 둠)
            self._clog(f"⌛ '{pend['text']}' — 반응 없음 ({pend.get('option')})")
            self._end_exchange(None)
        # (전엔 이야기하던 그것을 새로 알게 되면 한 번 더 말할 차례를 따로 줬다(_take_turn). 다시 짜기 ③에서 뺌 — 주고받는 중의
        #  차례는 그냥 다음 차례: 사람이 아기가 한 것을 받아 말하면 아기에게 차례가 온다)
        self._map_note(env, action)
        fev = getattr(env, "friend_event", None)
        if fev:
            self._friend_heard(fev, env, tick)
        self._plan_check(action)
        run = getattr(self, "_chunk_run", None)
        if run and (env.last_event or {}).get("type") == "utter":
            self._chunk_finish(False, "사람이 말을 걸어 멈춤", count=False)
        if tick % 20 == 0:
            self._growth_stage()
        self._surprise_retest(env, action)
        goal = (self.current_goal or {}).get("word")
        if goal:
            g = self.current_goal or {}
            m = g.setdefault("methods", {})
            m[action] = m.get(action, 0) + 1            # 이 목표에 어떤 방법을 써 봤나
            # 몇 걸음째 화면이 하나도 안 바뀌었나(새 화면도, 더 내려 본 것도 없음)
            g["still"] = g.get("still", 0) + 1 if env.last_effect in ("same", "end") else 0
            if env.last_effect == "new":
                # 이번 일에서 같은 화면에 몇 번째 왔나(같은 길을 맴도는지 알려고)
                vis = g.setdefault("visits", {})
                here_ = self._node_of(env.screen)
                vis[here_] = vis.get(here_, 0) + 1
            acts = g.setdefault("acts", [])
            kb = (getattr(self, "_node_before", None) or "?:").split(":", 1)[0]
            acts.append([action, kb, env.screen.kind, env.last_effect == "new"])   # 무엇을, 어느 화면에서, 어디로 갔나
            del acts[:-12]
            pend = getattr(self, "pending_utterance", None) or {}
            waiting_tone = bool(g.get("frame")) and pend.get("frame") == g.get("frame") and pend.get("word") == goal
            # 말로 받은 부탁은 사람 반응으로 끝난다(보여 줬다고 내가 생각해도, 사람이 좋아해야 끝)
            on_it = env.screen.title == goal or (env.screen.kind == "screen" and goal in (env.screen.title or ""))
            # 스스로 궁금해서 하러 간 일(자꾸 마주친 것·물었을 때 몰랐던 것, 그것을 다시 해 보기): 그것을 직접 눌러 보고 어떻게
            # 되는지(새 화면) 봤으면 알아낸 것이다 — 아이는 장난감이 어떻게 되는지 헷갈림 없이 보고 나면 새 장난감으로 옮겨
            # 갔고(Schulz & Bonawitz 2007), 아기는 뻔해진 것에서 눈을 뗐다(Kidd·Piantadosi·Aslin 2012). 전엔 화면 제목이 그
            # 낱말과 똑같아야만 해낸 것으로 쳐서, 켜면 제목이 다른 창이 뜨는 프로그램('시계.exe' → '시계')은 끝내 못 끝냈다
            # (LLM 부모로 잰 1000걸음 중 600~750걸음 — 진행기록 143 잰 것, 144).
            # 눌러서 열었든 다른 길로 그 화면에 왔든(뒤로 가기 등) 그것이 눈앞에 열렸으면 본 것이다(폴더처럼 내용 화면이 아닌 것도).
            # 그 이름으로 찾은 목록·못 찾음 화면은 제목이 같아도 그것이 열린 게 아니다.
            curious = self._curious_goal(g)
            pressed = getattr(self, "_pressed_before", None)
            opened = getattr(env.screen, "kind", None) in self.OPENED_KINDS
            tried_it = curious and env.last_effect == "new" and (
                (action in ("follow", "run") and pressed is not None and self._same_name(pressed, goal))
                or (opened and self._same_name(getattr(env.screen, "title", None), goal)))
            if not waiting_tone and (env.screen.kind in self._goal_kinds() or env.screen.kind == "screen") and on_it:
                self._finish_goal(True, action)
            elif tried_it:
                self._finish_goal(True, action)
            elif tick - (self.current_goal.get("since") or tick) >= (
                    SELF_PATIENCE if g.get("from") in ("self", "retry", "hypothesis", "recall") else self.GOAL_PATIENCE):
                self._finish_goal(False, "오래 못 찾음")

    def computer_request(self, word, source="human"):
        """사람(화면 채팅)이 '찾아줘' 한 것. 목표로 삼고, 살아가며 찾는다."""
        with self.lock:
            if (self.current_goal or {}).get("word") and self.current_goal["word"] != word:
                self._finish_goal(False, "새 부탁으로 바뀜")
            self.current_goal = {"word": word, "since": self.lived, "from": source}
            env = self._active_world()
            if env is not None and hasattr(env.person, "say"):
                env.person.say({"type": "request", "word": word, "text": f"{word} 찾아줘"})
            if env is not None and hasattr(env.person, "waiting_for"):
                env.person.waiting_for = word
            self._clog(f"🙋 부탁 받음(채팅): '{word}' 찾아줘")
            self.save()
            return self.current_goal

    # ───────────── 말 (겪어서 배우기) ─────────────
    UTTERANCE_PATIENCE = 40
    # 받아 줌(다시 짜기 ③): 내 차례 뒤 이만큼 걸음 안에 그 사람이 하던 이야기(같은 낱말)를 이어 말하면 내 차례가 통한 것.
    # 연구에선 2~3초 안에 받으면 이어진 것으로 봄(Gratier 2015·Zhang 2024). 시뮬에선 사람이 다음 걸음에 받고, 몸 동작은
    # 한 걸음 뒤에 하므로 2걸음 — 정해 둔 값. 귀띔(8걸음 뒤·3걸음 간격)은 받아 줌이 아님(아기가 한 걸 받은 게 아니라서).
    UPTAKE_STEPS = 2

    def _language(self):
        lang = getattr(self, "_lang", None)
        if lang is None:
            import language_learning as ll
            m, f = ll.Morphology(), ll.FrameLearner(random.Random(self.lived + 17))
            sp = ll.SpeechLearner(random.Random(self.lived + 29))
            sem = ll.SemanticMemory()
            st = getattr(self, "language_state", None) or {}
            m.restore(st.get("morph")); f.restore(st.get("frames")); sp.restore(st.get("speech"))
            sem.restore(st.get("semantic"))
            self._speech, self._semantic = sp, sem
            if st.get("semantic_seen") is not None:     # 뜻을 어디까지 정리했는지(다시 켜도 같게)
                self._semantic_seen = st["semantic_seen"]
            env = getattr(self, "_env", None)
            if env is not None:
                m.add_prior(getattr(env.source, "vocab", ()))   # 사전 표제어 = 기본 지식
            self._lang = lang = (m, f)
        return lang

    def _seen_names(self):
        """겪어서 아는 이름: 읽은 글 제목과 머릿속 지도에 적힌, 화면에서 본 이름(파일은 꼬리 뗀 이름도)."""
        names = set(getattr(self, "read_pages", {}) or {})
        mp = getattr(self, "map_state", None) or {}
        for row in (mp.get("seen") or {}).values():
            for n in row:
                if n:
                    names.add(n)
                    if "." in n:
                        names.add(n.rsplit(".", 1)[0])
        return names

    def _known_words(self):
        env = getattr(self, "_env", None)
        known = set(getattr(self, "read_pages", {})) | set(getattr(self, "curiosity", {}))
        if env is not None:
            known |= set(getattr(env.source, "vocab", ()))
        return known

    def compose_sentence(self, word, min_len=3):
        """들은 말·읽은 글에서 배운 순서로 word에 대한 문장을 지어낸다.
        함께 겪은 단어(같은 페이지에서 읽은 단어)를 조금 더 고른다. 못 만들면 None."""
        self._language()
        assoc = self._association(word)
        best = None
        for _ in range(4):
            text, conf, n = self._speech.generate(word, assoc=lambda t: assoc.get(t, 0.0), jump=assoc)
            if n >= min_len and (best is None or conf > best[1]):
                best = (text, conf)
        return best[0] if best else None

    def _association(self, word):
        """word와 함께 겪은 단어들(읽은 페이지 속 단어, 링크) — 겪은 만큼의 점수."""
        out = {}
        page = self.read_pages.get(word)
        if page:
            m, _ = self._language()
            for s in m.segments(page.get("text") or ""):
                if not s.startswith("~"):
                    out[s] = out.get(s, 0.0) + 1.0
        for link in (self.relations.get(word, []) if isinstance(getattr(self, "relations", None), dict) else []):
            out[link] = out.get(link, 0.0) + 0.5
        self._semantic_fresh()
        for w in self._semantic.related(word):
            out[w] = out.get(w, 0.0) + 0.5
        return out

    def _look_and_listen(self, word, tick):
        """읽은 단어의 그림·소리를 함께 겪는다(진짜 인터넷이면 진짜, 아니면 샘플).
        그림·단어 연결(sensory_word_experiences)에 쌓여 '생김새가 비슷한 말'이 된다."""
        if not isinstance(getattr(self, "sensory_word_experiences", None), list):
            self.sensory_word_experiences = []
        real = bool(SETTINGS.get('internet'))
        if HAS_VISION:
            try:
                desc = (getattr(self, "read_pages", {}).get(word) or {}).get("text")
                feats = vision.see(word, use_real=real and SETTINGS.get('real_image', False), description=desc)
            except Exception:
                feats = None
            if feats:
                self.sensory_word_experiences.append({"features": list(feats), "word": word, "lang": "ko",
                    "vision_source": "real_image" if real else "synthetic_image", "audio_source": None, "tick": tick})
        if HAS_AUDIO:
            try:
                feats = audio.hear(word, use_real=real and SETTINGS.get('real_sound', False))
            except Exception:
                feats = None
            if feats:
                self.sensory_word_experiences.append({"features": list(feats), "word": word, "lang": "ko",
                    "vision_source": None, "audio_source": "real_sound" if real else "synthetic_sound", "tick": tick})

    def looks_like(self, word, k=3):
        """생김새(그림 특징)가 비슷한 말 — 함께 겪은 그림으로."""
        rows = [r for r in getattr(self, "sensory_word_experiences", []) if r.get("word") == word and r.get("vision_source")]
        if not rows:
            return []
        guess = self.sensory_word_hypotheses(rows[-1]["features"])
        return sorted(((w, round(v, 3)) for w, v in guess.items() if w != word), key=lambda x: -x[1])[:k]

    def sense(self, modality, signal):
        """카메라·마이크로 들어온 것: 관측으로 남기고, 겪은 것 중 무엇과 닮았는지 짐작."""
        import uuid
        source = "camera" if modality == "vision" else "microphone"
        with self.lock:
            self.observe_unlabeled(list(signal), event_id=f"sense-{uuid.uuid4()}", modality=modality, source=source)
            guess = self.sensory_word_hypotheses(signal)
            top = sorted(guess.items(), key=lambda x: -x[1])[:3]
            self.save()
        return {"features": list(signal), "guess": [(w, round(v, 3)) for w, v in top],
                "say": (f"{top[0][0]} 같아" if top else "처음 보는 거야") if modality == "vision"
                       else (f"{top[0][0]} 소리 같아" if top else "처음 듣는 소리야")}

    def growth_view(self):
        """화면용: 평생 기억, 말 배운 것, 부탁 기록 — 지금까지 겪어서 생긴 것."""
        with self.lock:
            m, f = self._language()
            endings = sorted(((m.productivity(x), x) for x in m.suffix_stems), reverse=True)[:12]
            frames = []
            for key, v in f.values.items():
                if not isinstance(key, str):
                    continue
                n = f.tried(v)
                if n <= 0:
                    continue
                frames.append({"틀": key, "겪은 횟수": int(n),
                               "믿음": {o: round(a / (a + b), 2) for o, (a, b) in v.items() if a + b > 2.5}})
            frames.sort(key=lambda r: -r["겪은 횟수"])
            carried = {"이어받은 수": f.carried, "최근": [{"전 말투": a, "새로 나눈 말투": b} for a, b in f.carries[-5:]]}
            tones = sorted(((g - b, w, g, b) for w, (g, b) in f.tone_words.items() if g + b >= 2), reverse=True)
            pages = getattr(self, "read_pages", {})
            top = max(pages, key=lambda k: pages[k].get("times", 0)) if pages else None
            tried = [h for h in f.history if h[3] is not None]
            half = len(tried) // 2
            rate = lambda rows: round(sum(1 for h in rows if h[3]) / len(rows), 2) if rows else None
            return {
                "기억": self.memory_size(), "읽은 페이지": len(pages), "나이(걸음)": self.lived,
                "말": {"스스로 찾은 끝부분": [{"끝부분": x, "붙어 본 단어 수": n} for n, x in endings if n >= 2],
                       "말 틀": frames[:10],
                       "같은 말을 새로 나눠 들었을 때 겪은 것 이어받음": carried,
                       "좋은 반응 단어": [w for d, w, g, b in tones if d > 0][:6],
                       "아닌 반응 단어": [w for d, w, g, b in tones[::-1] if d < 0][:6],
                       "말 알아듣기 맞힌 비율(앞 절반→뒤 절반)": [rate(tried[:half]), rate(tried[half:])],
                       "지어낸 문장": self.compose_sentence(top) if top else None},
                "지금 찾는 것": (self.current_goal or {}).get("word"),
                "부탁 기록": list(self.goal_history[-10:]),
                "사람에게 물어본 것(대답 기다림)": self.questions_for_person(),
                "풀지 못한 것(잊지 않음)": sorted(({"말": w, "해 본 횟수": p.get("tries"), "써 본 방법": p.get("methods"),
                                              "처음": p.get("from")} for w, p in (getattr(self, "open_problems", None) or {}).items()),
                                             key=lambda r: -(r["해 본 횟수"] or 0))[:10],
                "푼 것": list((getattr(self, "solved_problems", None) or [])[-10:]),
                "묶어 생각한 것": self._concepts().view(),
                "가설": self._hypotheses().view(),
                "사람을 보고 배운 것": self._imitation().view(),
                "기억 세기": self._recall().view(self.lived),
                "놀란 것": list((getattr(self, "surprise_state", None) or {}).get("log", [])[-8:]),
                "배움이 느는 곳": self._lp().view(),
                "마음이 움직인 일": list((getattr(self, "emotion_state", None) or {}).get("log", [])[-8:]),
                "사람과 함께 배운 것": self._social_view(),
                "머릿속 지도": self._map_view(),
                "자라는 단계": self._growth_view(),
                "생각 그릇": self._plan_view(),
                "몸에 밴 동작": self._chunk_view(),
                "아는 느낌": self._know_view(),
                "해 보니 실행되는 것": self._run_view(),
                "잠": {"잔 횟수": (getattr(self, "sleep_state", None) or {}).get("count", 0),
                       "한 번에 깨어 있는 걸음(나이에 따라)": self._awake_span(),
                       "최근 잠": list((getattr(self, "sleep_state", None) or {}).get("log", [])[-5:])},
                "최근 한 일": list(self.computer_log[-15:]),
            }

    def site_view(self):
        """사이트 한 화면용(자주 부름 — 가벼운 것만): 위 줄(나이·단계·읽은 글·배운 말투·사람 부탁 해낸 수),
        지금 하는 것(보는 화면·찾는 것·방금 한 일), 배운 것(말투마다 믿는 뜻·반응 말·최근에 읽은 것·몰랐다가 알게 된 것·
        사람 부탁 기록), 아기가 사람에게 물어본 것."""
        with self.lock:
            m, f = self._language()
            frames = []
            for key, v in f.values.items():
                if not isinstance(key, str):
                    continue
                n = f.tried(v)
                if n <= 0:
                    continue
                bel = {o: a / (a + b) for o, (a, b) in v.items() if a + b > 2.5}    # 겪어 본 반응만
                if not bel:
                    continue
                best = max(bel, key=bel.get)
                frames.append({"말투": key, "뜻": best, "믿음": round(bel[best], 2), "겪은 수": int(n)})
            frames.sort(key=lambda r: -r["겪은 수"])
            tones = sorted(((g - b, w) for w, (g, b) in f.tone_words.items() if g + b >= 2 and not w.startswith("~")),
                           reverse=True)
            pages = getattr(self, "read_pages", {}) or {}
            recent = sorted(pages.items(), key=lambda kv: -((kv[1] or {}).get("last_tick") or (kv[1] or {}).get("first_tick") or 0))
            reqs = [g for g in self.goal_history if g.get("from") in self.PERSON_SOURCES][-10:]
            kn = self._knows()
            env = getattr(self, "_env", None)
            scr = getattr(env, "screen", None) if env is not None else None
            screen = None
            if scr is not None:
                words = list(scr.visible()) if hasattr(scr, "visible") else []
                screen = {"kind": scr.kind, "title": scr.title,
                          "text": str(getattr(scr, "text", "") or " ".join(words[:40]))[:300],
                          "links": [n for n in (scr.resolve(t) for t in words) if n][:12],
                          # 집 화면을 사이트에도(2026-12-09 ②): 아이콘·목록 화면은 화면에 있는 이름 전부, 아기 눈이 간 곳, 골라 둔 것
                          "names": ([str(w) for w in (getattr(scr, "words", None) or []) if str(w) != str(scr.title)][:30]
                                    if scr.kind in ("home", "folder", "results", "dict") else []),
                          "seen": [str(w) for w in words],
                          "selected": getattr(env, "selected", None)}
            seat = getattr(env, "person", None) if env is not None else None
            g = self.current_goal or {}
            now = self._growth_stage()
            return {
                "top": {"나이": self.stats().get("age_label") if hasattr(self, "stats") else None, "걸음": self.lived,
                        "단계": f"{now['id']}. {now['name']}", "다음 이정표": now.get("next"),
                        "읽은 글": len(pages), "배운 말투": len(frames),
                        "사람 부탁": [sum(1 for r in reqs if r.get("found")), len(reqs)]},
                "now": {"화면": screen,
                        "찾는 것": ({"말": g.get("word"), "걸음": self.lived - (g.get("since") or self.lived),
                                   "누가": g.get("from")} if g.get("word") else None),
                        "방금 한 일": list(self.computer_log[-20:])[::-1]},
                "learned": {"말투": frames[:12],
                            "좋다는 말": [w for d, w in tones if d > 0][:8],
                            "아니라는 말": [w for d, w in tones[::-1] if d < 0][:8],
                            "최근에 읽은 것": [{"말": t, "뜻": str((r or {}).get("text") or "")[:60], "읽은 수": (r or {}).get("times", 1)}
                                          for t, r in recent[:16]],
                            "물었을 때 몰랐던 것": kn.get("gap_seen", 0), "몰랐다가 스스로 알게 됨": kn.get("gap_learned", 0),
                            "들어서 안 것": self._heard_view(),
                            "사람 부탁": [{"말": r.get("word"), "해냄": bool(r.get("found")), "걸음": r.get("steps"),
                                         "어떻게": r.get("how"), "누가": r.get("from")} for r in reqs[::-1]]},
                "questions": self.questions_for_person(),
                "said": list(getattr(self, "said_log", None) or [])[-10:],     # 아기가 나에게 스스로 한 말
                "parent": seat.view() if hasattr(seat, "view") else None,     # 부모 자리(사용자·올라마)
                "outside": self.outside_view(),     # 집인지 밖인지·혼자 가도 되는 곳(⑦)
            }

    def _heard_view(self, k=10):
        """화면용: 사람에게 들은 말(최근 것부터) — 누가 말했고, 읽어서 확인했나(맞음·다름·아직). 2026-12-08부터 아기는 들은
        말을 모두 그 낱말에 대해 들은 것으로 남긴다(알려 주는 말인지 가리는 규칙 없음)."""
        rows = []
        idx = self._reply_words()
        for w, recs in (getattr(self, "heard_answers", {}) or {}).items():
            for i, r in enumerate(recs or []):
                t = r.get("text")
                if self._empty_reply(t, idx):
                    continue
                rows.append((r.get("tick") or 0, i, w, r))
        rows.sort(key=lambda x: (-x[0], -x[1]))
        rows = [(t, w, r) for t, _i, w, r in rows]
        return [{"말": w, "들은 말": str(r.get("text"))[:60], "누가": r.get("from"),
                 "읽어서": (None if r.get("matches_reading") is None else bool(r.get("matches_reading")))}
                for _, w, r in rows[:k]]

    def _semantic_fresh(self):
        """단어 나누기가 많이 늘었으면 읽은 글로 뜻을 다시 정리한다."""
        m, _ = self._language()
        n = sum(m.freq.values())
        if n - getattr(self, "_semantic_seen", -10 ** 9) >= 50:
            self._semantic.rebuild(m.segments)
            self._semantic_seen = n

    def meaning_of(self, word):
        """겪어서 배운 뜻: 읽은 설명, 함께 나온 말, 넓은 말 후보, 비슷한 말, 들은 말."""
        self._language()
        self._semantic_fresh()
        page = self.read_pages.get(word) or {}
        heard = [a for a in self.heard_answers.get(word, []) if not self._empty_reply(a.get("text"))]
        return {"word": word, "읽은 설명": page.get("text"), "출처": page.get("source"),
                "읽은 횟수": page.get("times", 0),
                "함께 나온 말": self._semantic.related(word),
                "넓은 말 후보": self._semantic.broader(word),
                "비슷한 말": self._semantic.similar(word),
                "생김새가 비슷한 말": self.looks_like(word),
                "묶음": self._group_view(word),
                "기억 세기": round(self._recall().strength(word)) if word in self._recall().items else None,
                "가설": [{"가설": h["claim"], "상태": h["status"]} for h in self._hypotheses().about(word)],
                "들은 말": [a["text"] for a in heard[-3:]],
                "들은 말이 읽은 것과 맞음": [a.get("matches_reading") for a in heard[-3:]],
                "기억 속 순간": len(self.recall(word, limit=1000))}

    def _compose_question(self, word, frame=None):
        """배운 질문 틀에 단어를 넣어 묻는 말을 만든다. 끝부분(~이/~가 등)은 받침 소리에 맞게, 들은 말에서 배운 대로 고른다.
        물음 틀은 사람이 물음꼴로 한 말에서 들은 것 중 그 조각을 말할 수 있는 것만(_usable_question_frames). 물음꼴로 들었으니
        물을 때도 끝을 올린다('?'). 쓸 틀이 없으면 (None, None) — 처음부터 넣어 두던 '낱말?'은 뺌(진행기록 135)."""
        if not word:
            return None, None
        m, f = self._language()
        frame = frame or f.choose_question(self._question_frames_for(word))
        if not frame:
            return None, None
        import language_learning as ll
        parts = frame.split()
        out = []
        for i, part in enumerate(parts):
            if part == "_":
                out.append(word)
            elif part.startswith("~") and i > 0 and parts[i - 1] == "_":
                # 같은 자리에 들어가 본 끝부분들 중 이 단어 소리에 맞는 것 — 반응을 배운 말투와 물음꼴로 들은 틀 모두에서(173)
                same_slot = {p2.split()[i] for p2 in set(f.values) | set(f.asked_heard) if isinstance(p2, str)
                             and len(p2.split()) == len(parts) and p2.split()[i].startswith("~")
                             and p2.split()[:i] == parts[:i] and p2.split()[i + 1:] == parts[i + 1:]}
                snd = self._speech.after_sound.get(ll._has_batchim(word), {})
                # 이 단어 소리 뒤에 붙는 걸 들은 만큼, 같으면 고른 틀 자신의 끝부분(아무렇게나 고르지 않게)
                out.append(max(sorted(same_slot or {part}), key=lambda x: (snd.get(x, 0), x == part)))
            else:
                out.append(part)
        return ll.SpeechLearner.render(out).rstrip("?？ ") + "?", frame

    # ───────────── 말할 수 있는 것(진행기록 135) ─────────────
    # 아기가 말할 수 있는 건 배운 것뿐이다: 들은 말·읽은 글은 그대로 기억해 그대로 따라 하고(컴퓨터의 강점 — 잊지 않음),
    # 낱말 하나만 따로 말할 땐 타고난 사전 낱말·겪어서 아는 이름이나 사람 말에서 되풀이해 들은 조각만. 들은 꼴을 다른
    # 낱말에 써 보는 것(물음 틀·'몰라')도 되풀이해 들은 뒤에야 — 한 번 들은 걸로는 되풀이되는 꼴인지 모른다. 그래서 처음엔
    # 배운 게 없어 짧고, 배운 만큼 길어진다(정해 둔 한도는 없다). 처음부터 넣어 두던 말('낱말?' 물음·'몰라')은 뺐다: 묻기·
    # '몰라'도 사람이 하는 걸 들은 뒤에 따라 한다.
    UNIT_AFTER = 2           # 사람 말 이만큼(서로 다른 말)에서 들어야 그 조각·꼴을 따로 쓸 수 있음 — 정해 둔 값(한 번 들은
                             # 건 아직 되풀이되는 것인지 모름)

    def _sayable_names(self):
        """타고난 사전 낱말과 겪어서 아는 이름(읽은 글 제목·화면에서 본 이름)."""
        env = getattr(self, "_env", None)
        names = set(self._seen_names())
        if env is not None:
            names |= set(getattr(env.source, "vocab", ()) or ())
        return names

    def _sayable(self, seg, f=None, names=None):
        """그 조각을 말할 수 있나(위)."""
        if not isinstance(seg, str) or not seg:
            return False
        f = f if f is not None else self._language()[1]
        names = names if names is not None else self._sayable_names()
        if not seg.startswith("~") and seg in names:
            return True
        return f.heard_units.get(seg, 0) >= self.UNIT_AFTER

    def _sayable_text(self, text):
        """그 말을 따로 쓸 수 있나: 나눈 조각이 다 말할 수 있는 것('몰라'처럼 들은 말을 다른 자리에 쓸 때)."""
        m, f = self._language()
        names = self._sayable_names()
        segs = m.segments(str(text or ""))
        return bool(segs) and all(self._sayable(sg, f, names) for sg in segs)

    # ───────────── 입으로 낼 수 있는 것(진행기록 148) ─────────────
    # 기억은 들은·읽은 그대로 다 한다(컴퓨터 강점 — 잊지 않음). 그런데 그걸 입으로 낼 땐 사람 아기처럼: 지금 배우는 낱말(눈길 간
    # 낱말)과 전에 내가 말해 본 조각만 들은 차례대로 내고 나머지는 빠진다(붙는 끝부분은 앞 조각이 남을 때만). 그래서 처음엔 낱말
    # 하나이고, 말해 본 조각이 늘수록 길어진다(정해 둔 한도 없음). 아이는 지금 배우는 낱말을 골라 따라 하고(Bloom·Hood·
    # Lightbown 1974), 따라 할 때 기능어·끝부분을 빼고 차례대로 남긴다(Brown·Fraser 1964 등 — Gerken 외 1990이 정리). 135에선
    # 들은 말을 통째로 따라 했는데, 늘 대답해 주는 LLM 부모와 지내자 LLM 말을 걸음마다 그대로 되풀이하는 고리가 생겼다(147).
    # 사용자 12-29: "알아서 해 인간처럼 / 나는 한단어만 말해 / 인간처럼 만들어".
    # 혼자 서지 못하는 줄기는 붙은 끝부분과 함께(진행기록 166): 위처럼 끝부분은 말해 본 것만 남기니, 말해 본 줄기 '있'이 끝부분
    # 없이 나왔다 — 2000걸음 산 아기(164 이어 살기 씨앗 13)가 한 말 166개(물음 칸 포함) 중 9개가 "시계 있"·"바닥 있"처럼 끝남. 우리말
    # 문장은 늘 문장 끝 어미로 끝나고, 우리말 아이 셋(1;8~2;11)은 두 살 전에 이미 문장 끝 어미로 부탁과 말함을 갈라 썼다(Choi
    # 1991, First Language 11:93 — 초록만). 그래서 줄기 — 사전(타고난 앎)의 낱말도 겪어서 아는 이름(그 토막)도 아니고, 들은·읽은
    # 말에서 거의 늘 다른 글자와 붙어서만 나온 조각('있'·'보이'·'재미있') — 은 입으로 낼 때 들은 그대로 붙은 끝부분까지 낸다
    # ("시계 있어"). 사전 낱말·아는 이름(이름말 대부분)과 통째로 들은 덩어리('기계는' — 아직 나눠 듣지 못한 것)는 그대로.
    # 가려 온 길(166 보탬): '사람 말에서 끝부분 없이 혼자 나온 적이 없는 조각'은 LLM 부모가 아기의 '있'을 받아 "있 이라는 글자를
    # 찾았구나"라고 하자 혼자 선 것이 됐고 이름말도 거의 늘 조사가 붙어 안 갈렸다('나무' 14번·'시간' 18번 모두). '사전 낱말이
    # 아닌 조각'은 아직 나눠 듣지 못한 덩어리('기계는'·'이런'·'거야')까지 줄기로 쳐서, 그것만 든 말엔 눈길이 안 갔다(round133).
    # 그래서 '붙어서 나온 횟수가 통째로 나온 횟수보다 많음'으로 — 몇 번 혼자 받아 말해도 수백 번 붙어 나온 '있'은 줄기다.
    # 문법 낱말처럼 들리는 것엔 눈길이 덜 간다(진행기록 174): 씨앗 7(172 코드, 1500걸음)의 따라 한 말 39개 중 열여덟쯤이
    # '거'(셋)·'것'(둘)·'네'(둘)·'그'·'수' 같은 것이었다 — 그중 '네'·'것'·'거'는 들은 사람 말에 가장 자주 나온 낱말들(들은 말 수로
    # 51·38·28, '화면' 20·'시계' 11). 갓난아기도 소리 꼴(짧고 약함)로 내용어와 문법 낱말을 가르고(Shi·Werker·Morgan 1999,
    # Cognition 72:B11), 6개월이면 문법 낱말보다 내용어를 더 오래 듣는다(Shi & Werker 2001, Psychological Science 12:70–75 —
    # 초록만). 가르는 단서는 자주 나옴(분포)과 꼴(짧음·약함)이 함께다(Shi 2014 개관; Shi·Cutler·Werker·Cruickshank 2006 —
    # 빈도와 꼴 — 초록·요약만). 글로 듣는 아기에게 꼴의 단서는 길이다. 그래서: 한 글자이고, 그 말에 든 조각들이 들린 평균보다
    # 더 자주 들은 것은 그 말의 바탕(문법 낱말 같은 것)으로 듣고 눈길이 가지 않는다 — 가리킨 것·내가 하던 일의 그것은 빼지 않음.
    # 정해 둔 낱말 목록은 없다: 같은 '눈'도 그 말의 다른 조각보다 덜 들었으면 눈길이 간다(한 글자 내용어 — 눈·물·배·귀).
    def _background_pieces(self, cands, segs):
        """그 말에서 바탕으로 들리는 낱말들(cands 가운데): 한 글자이고, 그 말의 다른 낱말들(끝부분·혼자 못 서는 조각·반응 말은
        빼고 — 그것들은 애초에 낱말이 아님) 가운데 전에 들은 것들이 나온 이야기 수의 평균보다 더 여러 이야기에서 들은 것. 처음
        듣는 낱말은 견줄 거리가 못 된다(아직 어느 이야기에서도 안 들음). 끝부분까지 견주면 끝부분이 가장 여러 이야기에 나와서
        '네'(이야기 30)도 그 말의 평균보다 적게 들렸다(잰 것 174, 1462걸음 "공간이야! 맞아, 네가 보는 모든 것들이…" — 176).
        되풀이 횟수가 아니라 이야기 수로 본다: 한 이야기 속에서 그것에 대해 거듭 말한 내용어('곧 이라는 글자가 보이네'·'곧
        이라는 글자 옆에…'·'곧 이라는 글자가 또…')는 바탕이 아니다(174 처음 것은 되풀이 횟수로 봐서 그것까지 바탕으로
        들었다 — 시험 155). 문법 낱말은 어느 이야기에나 나온다(Roy 외 2015의 'with')."""
        m, f = self._language()
        ctx = getattr(f, "contexts", None)
        if ctx is None:
            return set()
        words = {s_ for s_ in (segs or ()) if isinstance(s_, str) and s_ and not s_.startswith("~")
                 and not f.reaction_word(s_) and not self._bound_piece(s_)}
        out = set()
        for s_ in cands:
            if not (isinstance(s_, str) and len(s_) == 1 and "가" <= s_ <= "힣"):
                continue
            others = [n_ for n_ in (ctx(t_) for t_ in words if t_ != s_) if n_ > 0]
            if others and ctx(s_) > sum(others) / len(others):
                out.add(s_)
        return out

    def _bound_piece(self, seg):
        """혼자 서지 못하는 조각(줄기)인가(위): 사전 낱말도 아는 이름(이름의 한 토막 — '메모장.exe'의 'exe' — 도)도 아니고, 사람
        말 UNIT_AFTER개 넘게에서 들었고, 들은·읽은 말에서 다른 글자와 붙어 나온 횟수가 통째로 나온 횟수보다 많은 조각."""
        if not isinstance(seg, str) or not seg or seg.startswith("~"):
            return False
        m, f = self._language()
        if seg in m.prior or seg in m.names:
            return False
        import language_learning as ll
        c = getattr(self, "_name_parts_cache", None)
        if c is None or c[0] != len(m.names):
            c = self._name_parts_cache = (len(m.names), {tk for n in m.names for tk in ll.tokens_of(str(n))})
        if seg in c[1]:
            return False
        if f.heard_units.get(seg, 0) < self.UNIT_AFTER:
            return False
        attached = sum(m.suffix_stems.get(s_, {}).get(seg, 0) for s_ in m.stem_suffixes.get(seg, ()))
        return attached > m.freq.get(seg, 0)

    def _said_units(self):
        """내가 말해 본 조각(말한 횟수)."""
        c = getattr(self, "said_units", None)
        if not isinstance(c, Counter):
            c = self.said_units = Counter(c or {})
        return c

    def _note_said(self, text, own=True):
        """내가 한 말의 조각을 '말해 본 것'에 더함. own: 방금 들은 말을 바로 따라 한 게 아니라 내 말(읽은 것·들은 것을 꺼내
        말함·물음·스스로 말 걸기)이면 그 길이를 '내 말로 해 본 가장 긴 말'에 견주고(아래 _own_reach), 그 낱말·낱말 잇기를
        '내 말로 해 본 것'에 더함(아래 _in_progress)."""
        if not text:
            return
        m = self._language()[0]
        c = self._said_units()
        for seg in set(m.segments(str(text))):
            if isinstance(seg, str) and seg:
                c[seg] += 1
        if own:
            n = len(str(text).split())
            if n > (getattr(self, "own_said_max", 0) or 0):
                self.own_said_max = n
            seq, ou = self._word_seq(text), self._own_units()
            for i in range(len(seq)):
                for j in range(i + 1, len(seq) + 1):
                    ou[" ".join(seq[i:j])] += 1

    # 바로 따라 하는 것은 아직 내 말로 안 해 본 것(진행기록 154): 따라 하던 아이들에서 따라 한 낱말과 제 말로 쓴 낱말은 서로
    # 다른 무리였고, 어떤 낱말은 따라 하다가 제 말로 쓰게 됐다(Bloom·Hood·Lightbown 1974 — 여섯 아이). 아이가 낱말을 따라 한
    # 건 그 낱말과 그것이 가리키는 것이 새로울 때였다 — 따라 하기는 전에 없던 낱말을 남이 준 대로 써 보는 것(Leonard 외 1979, 실험
    # 셋 — 초록만). 낱말을 따라 해서 새 낱말을 들이는 아이도, 아는 낱말로 된 말을 따라 해서 새 짜임을 들이는 아이도 있었다(Bloom
    # 외 1974를 Snow 1989가 정리). 그래서 바로 따라 했을 때 나올 말이 이미 내 말로 해 본 낱말(여럿이면 그 낱말 잇기)뿐이면 따라
    # 하기는 하지 않는다(정해 둔 수 없음 — 한 번이라도 내 말로 했으면). 153 씨앗 13: 부모가 같은 이야기를 이어 가면 이미 제 말로
    # 하던 낱말을 걸음마다 따라 했다("감정" 6번 연달아 — 따라 한 말 17개 중 13개가 이미 제 말로 해 본 낱말뿐).
    def _own_units(self):
        """내 말(바로 따라 한 게 아닌 말)로 해 본 낱말과 낱말 잇기(차례대로 이어진 낱말들 → 횟수)."""
        c = getattr(self, "own_units", None)
        if not isinstance(c, Counter):
            c = self.own_units = Counter(c or {})
        return c

    def _word_seq(self, text):
        """말의 낱말 차례(붙은 끝부분을 뺀 조각들)."""
        m = self._language()[0]
        return [s for s in m.segments(str(text or "")) if isinstance(s, str) and s and not s.startswith("~")]

    def _in_progress(self, text):
        """그 말이 아직 배우는 중인가: 그 낱말(여럿이면 그 낱말 잇기)을 아직 내 말로 해 본 적이 없음(위)."""
        seq = self._word_seq(text)
        return bool(seq) and " ".join(seq) not in self._own_units()

    # 받아 준 말은 이미 아는 것(진행기록 155): 한 낱말 시기의 아이는 그 자리에서 새것(바뀌는 것·아직 안 정해진 것)을 말했고, 가장
    # 새것을 말하고 나서도 말을 이어 가면 그다음 새것을 말했다. 못 알아들었으면 알아들을 때까지 같은 것을 다시 말했고, 같은 일이
    # 되풀이되면 같은 것을 다시 말하기도 했지만 말 자체가 줄었다. 두 낱말 때는 이미 다 아는 것은 빼고 말했다(Baker & Greenfield
    # 1988, Language Sciences 10 — 네 아이, 한 낱말 말은 맞춰 볼 수 있던 세 아이의 41개 중 37개가 이 규칙대로; 앞선 17~19개월
    # 연구는 117개 중 107개 — 본문을 가져오기 도구가 옮긴 것으로 읽음). 그래서 같은 사람과 주고받는 동안 그 사람이 내 말을 받아 이어 가면 그 말의 낱말은 이제 둘이
    # 아는 것이 되고, 그 주고받음에선 그것 말고 새것이 있는 말(읽은 것·들은 것·따라 하기)만 한다 — 새것이 없으면 말은 안 함(몸 동작·
    # 가만히는 됨). 못 알아들었을 때 다시 말하기(말:다시 — 143)는 그대로, 주고받음이 끝나면 다시 처음부터. 153 씨앗 13: 부모가
    # 받아 줄 때마다 "곧 바로"(읽은 것)를 9번 연달아 말했다.
    def _informative(self, text, given):
        """그 말에 이 주고받음에서 아직 받아들여지지 않은 낱말이 있나(위)."""
        seq = self._word_seq(text)
        return bool(seq) and any(w not in given for w in seq)

    # 따라 하는 것은 그 말 속에서 아직 배우는 낱말(진행기록 157): 아기는 들은 말에서 아는 낱말도 새 낱말도 따라 했는데, 새 낱말을
    # 따라 한 것만 뒤에 늘어난 어휘(이름말·그 밖의 말 모두)와 이어졌다(Masur & Eichorst 2002, Merrill-Palmer Q. 48 — 20명, 13·17·
    # 21개월, 초록만). 낱말을 따라 하는 건 그 낱말과 가리키는 것이 새로울 때였다(Leonard 외 1979 — 154). 154·155로 이미 내 말로 한
    # 낱말과 이 주고받음에서 받아들여진 낱말은 따라 하지 않게 하자 따라 하기가 아예 사라졌다(155 씨앗 13: 425걸음에 0번 — 눈길은
    # 늘 하던 이야기의 그것(이미 아는 것)으로 가고, 따라 하는 말은 그 낱말을 가운데 두었기 때문). 그래서 눈길 간 낱말이 이미 내 말이거나
    # 둘이 아는 것이면, 그 말 속에서 아직 배우는 낱말 — 가리키는 것이 있고(화면에 보이는 것·읽은 것·본 이름) 말할 수 있고 아직 내
    # 말로 안 해 본 것 — 중 눈길이 갈 만한 것(content_word: 아는 것·덜 들은 것)을 가운데 두고 따라 한다. 그 사람이 내가 한 그 낱말을 받아 말하면 받아 준
    # 것이고 그 말은 그것에 대한 말이다(위 _hear_body — 엄마는 아기가 따라 한 낱말을 받아 되풀이해 주었다, Olson & Masur 2012,
    # J Child Lang 39 — 1;1·1;5·1;9, 초록만).
    def _echo_text(self, word, text, given=()):
        """바로 따라 하면 나올 말(위): 들은 말이 없으면 그 낱말(말할 수 있으면). 따라 할 새것이 없으면 눈길 간 낱말을 가운데 둔
        말(아직 배우는 게 아니라 _responses_for는 고르지 않음)."""
        if not text:
            return word if self._sayable(word) else None
        tgt = self._echo_target(word, text, given) or word
        return self._reproduce(self._phrase_with(text, tgt), tgt, limit=self._own_reach(), own=True, echo=True)

    def _echo_target(self, word, text, given=()):
        """따라 할 때 가운데 둘 낱말(위): 눈길 간 낱말을 가운데 둔 말이 아직 배우는 중(낱말이든 낱말 잇기든 — 154)이고 새것이
        있으면(155) 그 낱말, 아니면 그 말 속에서 아직 배우는 낱말, 그런 것도 없으면 None."""
        given = set(given or ())
        mine = (self._reproduce(self._phrase_with(text, word), word, limit=self._own_reach(), own=True, echo=True)
                if text else word)
        if mine and self._in_progress(mine) and self._informative(mine, given):
            return word
        if not text:
            return None
        own = self._own_units()
        m, f = self._language()
        # 그것이 가리키는 것이 있는 낱말만: 지금 화면에 보이는 것·읽어 본 것·전에 본 이름. 사전에 있을 뿐인 낱말('마치'·'모든'·
        # '것' 같은 것)은 아님 — 아이가 낱말을 따라 한 건 그 낱말과 가리키는 것이 새롭고 그 자리에서 그것이 뜻있을 때였다
        # (Leonard 외 1979). 처음엔 사전 낱말도 넣었더니 LLM 부모의 말마다 '마치'·'모든'·'많이'·'내'를 따라 했다(158 씨앗 13).
        view = self._in_view(getattr(self, "_env", None))
        grounded = (set(getattr(self, "read_pages", {}) or {}) | set(self._seen_names()) | view
                    | {str(n).rsplit(".", 1)[0] for n in view if n})
        names = self._sayable_names()
        segs_ = m.segments(str(text))
        cands = [s_ for s_ in segs_ if isinstance(s_, str) and not s_.startswith("~") and s_ != word
                 and s_ in grounded and s_ not in own and s_ not in given and self._sayable(s_, f, names)]
        cands = [s_ for s_ in cands if s_ not in self._background_pieces(cands, segs_)]   # 문법 낱말처럼 들리는 것은 아님(174)
        return f.content_word(cands, self._known_words(), grounded) if cands else None

    # 바로 따라 하는 말의 길이(진행기록 153): 아이가 바로 따라 한 말은 어른 말보다 훨씬 짧았고 제 말보다도 길지 않았다 —
    # 2;8 아이의 따라 한 말 평균 3.02, 어른 말 6.13, 제 말 3.59(Stine & Bohannon 1983 — 한 아이, 3;0엔 따라 한 말 4.13이 제 말
    # 3.73보다 길었음 — 따라 한 말 수가 24개로 적음), 여러 아이에서 제 말이 따라 한 말보다 길었다(Tager-Flusberg & Calkins 1990). 그래서 들은 말을 바로 따라 할 땐 내 말로 해 본 가장 긴 말만큼까지만 낸다
    # (그 말로 해 본 게 아직 없으면 낱말 하나 — 정해 둔 수 없음, 내 말이 길어지는 만큼 따라 하는 말도 길어짐). 남기는 것은 눈길 간
    # 낱말과 그 언저리, 될 수 있으면 끝쪽: 아이는 힘준 음절과 끝에 오는 음절을 더 따라 했고(Blasdell & Jensen 1970), 힘준 낱말과
    # 그 낱말이 든 마디를 따라 했다(Risley & Reynolds 1970). 전엔 말해 본 조각이면 몇 개든 다 따라 해서, 부모가 아기 말을 받아
    # 하나씩 늘려 말하면 따라 한 말도 같이 길어졌다(149 씨앗 13 "게 게 메모장 게 …" 15낱말, 151 "미니 몸 감각 몸 몸 긁고").
    # 따라 하는 말도 내 말을 내는 길로(진행기록 163): 162로 기억에서 꺼내 하는 내 말이 전에 한 말에서 한 군데만 바꾼 것이 되자
    # 내 말은 한두 낱말인데 바로 따라 한 말은 늘 세 낱말까지 나왔다(162 이어 살기 씨앗 13, 350걸음: 내 말 11개 모두 두 낱말 이하,
    # 따라 한 말 22개 중 12개가 세 낱말 — "네 모든 것", "공과금 것 생활"). 아이들(보통 아이·다운 증후군·자폐 아이 넷씩, 1년)의
    # 제 말은 거의 늘 따라 한 말보다 길었고 더 앞선 짜임을 담았다(Tager-Flusberg & Calkins 1990, J Child Lang 17:591 — 초록만).
    # 그래서 바로 따라 하는 말도 내 말과 같은 길로 낸다: 전에 한 내 말에서 한 군데만 바꾼 것(162 — 따라 하는 낱말을 덧붙이거나
    # 바꿔 넣음), 그리고 길이는 내 말로 해 본 가장 긴 말까지(위). 새 짜임은 내 말에서 먼저 나오고 따라 하는 말은 그 뒤를 따른다.
    # 따라 하는 것은 새것이 든 가장 짧은 마디(진행기록 165): 163은 되는 것 중 가장 긴 마디를 따라 해서, 따라 하는 낱말 옆에 말해 본
    # 낱말이 있으면 늘 붙였다 — LLM 부모 말에 잦은 '것'이 가장 자주 붙음(164 이어 살기 씨앗 13, 400걸음: 따라 한 말 26개 중 7개가
    # "그림 것"·"공책 것"·"경제 것" 꼴). 아이는 지금 배우는 낱말·짜임을 골라 따라 했고(Bloom·Hood·Lightbown 1974 — 154), 따라 한
    # 말은 제 말보다 짧았다(Stine & Bohannon 1983 — 153, Tager-Flusberg & Calkins 1990 — 위). 그래서 바로 따라 할 땐 아직 내 말로
    # 안 해 본 것이 든 가장 짧은 마디: 새 낱말이면 그 낱말 하나, 낱말은 이미 내 말이고 잇기가 새것이면 그 잇기(같으면 끝쪽).
    def _own_reach(self):
        """바로 따라 할 때 낼 수 있는 낱말 수: 내 말로 해 본 가장 긴 말(아직 없으면 1)."""
        return max(1, int(getattr(self, "own_said_max", 0) or 0))

    # 내 말은 전에 내가 한 말에서 한 군데만 바꿔(진행기록 162): 160에선 읽은 것·들은 것을 꺼내 말할 때 '내 말로 해 본 가장 긴 말 +
    # 1'까지 냈다(그 전엔 말해 본 조각이면 다 내서 "널다 txt 다림질 txt 빨래 …" 열한 낱말이 한 번에 나옴 — 157 보탬). 그런데 말할
    # 때마다 그 한도가 하나씩 올라, 1000걸음 산 아기를 이어 살리자(161 씨앗 13) 1050~1073걸음 사이에 넷 → 다섯 → 여섯 낱말로
    # 늘었고 늘어난 말은 들은 낱말을 늘어놓은 것이었다("봄 날씨 겨울 공기" → "가족 행사 모습 네 감각" → "가족 행사 주 감각 감정 네").
    # 두 살 아이(2;1)의 여러 낱말 말 295개 중 63%는 전에 통째로 한 말이었고, 나머지 새 말의 74%는 전에 한 말에서 한 군데만 바뀐
    # 것이었다 — 대개 전에 한 말(또는 그 틀)에 낱말 하나(주로 이름말)를 바꿔 넣은 것, 그다음은 전에 한 말의 앞이나 끝에 낱말 하나를
    # 덧붙인 것(Lieven·Behrens·Speares·Tomasello 2003, J Child Lang 30:333 — 한 아이, 초록만). 두 살 두 아이의 새 말은 낱말·낱말
    # 잇기 하나하나에 묶인 문법으로 잘 설명됐고 세 살에 크게 넓어졌다(Bannard·Lieven·Tomasello 2009, PNAS 106:17284 — 초록만).
    # 아이의 말은 한 낱말 → 두 낱말 → … 차츰 길어진다(Brown 1973). 그래서 기억에서 꺼내 하는 내 말은: 낱말 하나는 늘 되고, 여러
    # 낱말이면 전에 내 말로 한 낱말 잇기(그 일부도) 그대로, 그 앞이나 끝에 낱말 하나 덧붙인 것, 그 한 자리에 다른 낱말을 바꿔 넣은
    # 것만 — 들은·읽은 차례대로, 그중 가장 긴 것(같으면 끝쪽). 정해 둔 길이는 없다: 가장 긴 말은 전에 한 가장 긴 말에 하나를 덧붙일
    # 때만 늘어난다. 바로 따라 하는 말도 같은 길로, 내 말의 가장 긴 것까지(153·163).
    def _own_index(self):
        """내 말로 해 본 낱말 잇기를 그 안의 낱말로 찾기(낱말 → 잇기들). 내 말이 늘 때만 다시 만듦."""
        own = self._own_units()
        c = getattr(self, "_own_idx_cache", None)
        if c is not None and c[0] is own and c[1] == len(own):
            return c[2]
        idx = {}
        for u in own:
            seq = tuple(str(u).split())
            for w_ in set(seq):
                idx.setdefault(w_, []).append(seq)
        self._own_idx_cache = (own, len(own), idx)
        return idx

    def _own_frames(self):
        """내 말로 해 본 낱말 잇기의 한 자리를 비운 꼴들('봄 날씨' → '_ 날씨'·'봄 _') — 한 자리 바꿔 넣기(162)."""
        own = self._own_units()
        c = getattr(self, "_own_frames_cache", None)
        if c is not None and c[0] is own and c[1] == len(own):
            return c[2]
        fr = set()
        for u in own:
            seq = str(u).split()
            if len(seq) >= 2:
                for i in range(len(seq)):
                    fr.add(" ".join(seq[:i] + ["_"] + seq[i + 1:]))
        self._own_frames_cache = (own, len(own), fr)
        return fr

    def _changes_from_own(self, seq):
        """그 낱말 차례가 전에 한 내 말에서 몇 군데 바뀌었나(162): 0 그대로, 1 앞이나 끝에 하나 덧붙임·한 자리 바꿔 넣음·처음
        하는 낱말 하나, 그보다 많으면 None."""
        own = self._own_units()
        if " ".join(seq) in own:
            return 0
        if len(seq) <= 1:
            return 1
        if " ".join(seq[1:]) in own or " ".join(seq[:-1]) in own:
            return 1
        fr = self._own_frames()
        if any(" ".join(seq[:i] + ["_"] + seq[i + 1:]) in fr for i in range(len(seq))):
            return 1
        return None

    def _own_fit(self, heads, at, limit=None, contiguous=False, keyed=False):
        """꺼내 말할 낱말 자리(위): heads(들은·읽은 차례의 낱말 — 같은 낱말 없음) 중 at(눈길 간 낱말 자리)을 품고 전에 한 내 말에서
        한 군데만 바뀐 것 중 가장 긴 것 — 같으면 덜 바뀐 것(아이 말은 대개 전에 통째로 한 말), 그다음 끝쪽. limit: 그보다 긴 것은
        안 냄. contiguous: 바로 따라 할 때(163·165) — 들은 차례에서 이어진 마디만, 아직 내 말로 안 해 본 것이 든 가장 짧은 마디(새
        낱말이면 그 낱말 하나), 같은 길이면 끝쪽(아이는 끝에 오는 것을 더 따라 했다 — 153). 그런 게 없으면 그 낱말 하나."""
        n = len(heads)
        best = []

        def consider(ps, ch):
            if at is not None and at not in ps:
                return
            if limit and len(ps) > limit:
                return
            key = (ch, -len(ps), ps[-1], ps[0]) if contiguous else (len(ps), -ch, ps[-1], ps[0])
            if not best or key > best[0]:
                best[:] = [key, ps]

        if contiguous:
            for i in range(n):
                for j in range(i, n):
                    if limit and j - i + 1 > limit:
                        break
                    if at is not None and not i <= at <= j:
                        continue
                    ch = self._changes_from_own(list(heads[i:j + 1]))
                    if ch is not None:
                        consider(list(range(i, j + 1)), ch)
            ps_ = best[1] if best else ([at] if at is not None else ([n - 1] if n else []))
            return (best[0] if best else None, ps_) if keyed else ps_
        pos = {h: i for i, h in enumerate(heads)}
        idx = self._own_index()
        units = set()
        for h in heads:
            units.update(idx.get(h, ()))
        for u in units:
            k = len(u)
            ps = [pos.get(x) for x in u]
            if None not in ps and all(a < b for a, b in zip(ps, ps[1:])):
                consider(ps, 0)                                 # 전에 한 말 그대로
                if at is not None and at not in ps:
                    if at < ps[0] or at > ps[-1]:
                        consider(sorted(ps + [at]), 1)          # 앞이나 끝에 그 낱말을 덧붙임
                else:
                    if ps[-1] + 1 < n:
                        consider(ps + [ps[-1] + 1], 1)          # 끝에 낱말 하나 덧붙임
                    if ps[0] >= 1:
                        consider([ps[0] - 1] + ps, 1)           # 앞에 낱말 하나 덧붙임
            if k < 2:
                continue
            for i in range(k):                                  # 한 자리에 다른 낱말을 바꿔 넣음
                rest = ps[:i] + ps[i + 1:]
                if None in rest or not all(a < b for a, b in zip(rest, rest[1:])):
                    continue
                lo = ps[i - 1] if i > 0 else -1
                hi = ps[i + 1] if i + 1 < k else n
                if at is not None and at not in rest:
                    fill = [at] if lo < at < hi and heads[at] != u[i] else []
                else:
                    fill = [p_ for p_ in range(lo + 1, hi) if heads[p_] != u[i]][-1:]
                for p_ in fill:
                    consider(sorted(rest + [p_]), 1)
        ps_ = best[1] if best else ([at] if at is not None else ([n - 1] if n else []))
        return (best[0] if best else None, ps_) if keyed else ps_

    def _reproduce(self, text, word=None, limit=None, own=False, echo=False):
        """기억한 말(들은 말·읽은 글)을 입으로 낼 때 나오는 말: 지금 배우는 낱말(word)과 전에 말해 본 조각만 차례대로(위).
        limit: 낼 낱말 수(바로 따라 할 때 — 위 _own_reach). own: 내 말을 내는 길로 — 전에 한 내 말에서 한 군데만 바꾼
        것까지(위 _own_fit — 기억에서 꺼내 하는 말 162, 바로 따라 하는 말 163) — 아직 낼 수 없는 낱말이 끼면 거기서 끊긴 토막
        안에서만(171). echo: 방금 들은 말을 바로 따라 함 — 그 낱말이 든 이어진 토막만(163·169). 낼 게 없으면 None."""
        if not text or not str(text).strip():
            return None
        import language_learning as ll
        m = self._language()[0]
        said = self._said_units()
        segs = m.segments(str(text))
        # 문법 낱말처럼 들리는 것(바탕 — 174·176)은 입으로 낼 때 빠진다(진행기록 179): 아이가 들은 말을 다시 낼 때 빠뜨리는 건
        # 거의 다 가볍게 소리 나는 문법 조각이다(Gerken 외 1990 — 169). 끝부분처럼 그 조각만 빠지고 거기서 끊기지는 않는다(앞뒤
        # 낱말은 한 토막 그대로). 지금 배우는 그 낱말(word)은 그대로. 전엔 말해 본 적이 있으면 '수'·'데'도 남아 "사람 생각 수"·
        # "바로 데"처럼 나왔다(잰 것 176·177 이어 살기).
        plain = self._background_pieces([s_ for s_ in segs if s_ != word], segs) if segs else set()
        out, kept, bound = [], False, False
        for seg in segs:
            if seg.startswith("~"):
                # 끝부분은 붙을 앞 조각이 남아 있고 말해 본 것일 때만 — 앞 조각이 혼자 서지 못하는 줄기면 들은 그대로(166)
                kept = kept and (bound or said.get(seg, 0) > 0)
            elif seg in plain:
                kept = False                                 # 빠짐(붙은 끝부분도) — 끊기지는 않음
                continue
            else:
                kept = seg == word or said.get(seg, 0) > 0
                bound = kept and self._bound_piece(seg)
                if not kept and (echo or own):
                    out.append(None)                        # 낼 수 없는 낱말 — 따라 하는·꺼내 하는 토막은 여기서 끊김(169·171)
            if kept:
                out.append(seg)
        if word and not str(word).startswith("~") and word not in segs:
            out = [word] + ([None] if (echo or own) else []) + out   # 그 낱말에 대해 읽은·들은 말에 낱말이 없으면 낱말부터
        runs = [[]]                                         # 낱말 = 조각 하나 + 붙은 끝부분들, 이어진 낱말 토막(169)
        for seg in out:
            if seg is None:
                runs.append([])
            elif seg.startswith("~") and runs[-1]:
                runs[-1][-1].append(seg)
            else:
                runs[-1].append([seg])
        runs = [r_ for r_ in runs if r_]
        withw = [r_ for r_ in runs if any(w_[0] == word for w_ in r_)]
        if echo:
            # 바로 따라 할 땐 그 낱말이 든 이어진 토막에서만(169): 사이의 낱말을 건너뛰어 잇지 않음(없으면 끝쪽 토막)
            cands = [(withw or runs or [[]])[-1]]
        elif own:
            # 기억에서 꺼내 할 때도 이어진 토막에서(171): 그 낱말이 든 토막, 그 낱말이 없는 글(읽은 설명)이면 그 낱말 + 토막 하나
            if word in segs and withw:
                cands = [withw[-1]]
            elif runs and runs[0] and runs[0][0][0] == word:
                cands = [runs[0]] + [runs[0] + r_ for r_ in runs[1:]]
            else:
                cands = runs[-1:] or [[]]
        else:
            cands = [[w_ for r_ in runs for w_ in r_]]
        best = None
        for words in cands:
            # 같은 낱말을 또 내지 않음(진행기록 159): 이미 낸 낱말을 다시 내는 건 새것이 없다 — 뒤의 것(끝쪽)을 남김
            seen_, keep_ = set(), []
            for w_ in reversed(words):
                if w_[0] not in seen_:
                    seen_.add(w_[0])
                    keep_.append(w_)
            words = list(reversed(keep_))
            key = None
            if own:
                heads = [w_[0] for w_ in words]
                at = next((i for i, h in enumerate(heads) if h == word), None)
                key, ps = self._own_fit(heads, at, limit, contiguous=echo, keyed=True)
                words = [words[i] for i in ps]
            elif limit and len(words) > limit:
                at = next((i for i, w_ in enumerate(words) if w_ and w_[0] == word), None)
                start = len(words) - limit if at is None else min(at, len(words) - limit)
                words = words[start:start + limit]          # 눈길 간 낱말을 품은 끝쪽 마디
            if best is None or (key is not None and (best[0] is None or key > best[0])):
                best = (key, words)
        words = best[1] if best else []
        out = [seg for w_ in words for seg in w_]
        return ll.SpeechLearner.render(out) or None

    # 따라 할 땐 그 낱말이 든 한 마디에서(진행기록 159): 아이의 따라 하기는 남이 한 한 마디의 일부를 바로 다음 차례에 하는 것이고
    # (Stine & Bohannon 1983의 정의), 아이는 끝에 오는 것을 더 따라 했다(Blasdell & Jensen 1970 — 153). 줄여 따라 할 때 아이는
    # 뜻을 실은 낱말만 차례대로 남기고(Brown & Bellugi 1964), 이미 아는 것·되풀이는 빼고 새것을 말했다(Baker & Greenfield 1988 —
    # 155). LLM 부모는 한 차례에 두세 마디를 말해서, 마디를 넘나들며 따라 하거나 같은 낱말을 두 번 냈다(157 보탬 씨앗 13: "물 물",
    # "물 다른 물", "계절 계절"). 그래서 바로 따라 할 땐 그 낱말이 든 마지막 마디에서 따라 하고, 같은 낱말은 한 번만 낸다(위).
    # 기억에서 꺼내 하는 내 말도 한 마디에서(진행기록 167): 162로 내 말을 전에 한 말에서 한 군데만 바꾸게 하자, 기억한 말(부모의
    # 한 차례·읽은 글)의 여러 마디에서 낱말을 건너 모아 "있구나 감각 감정"·"행사 있구나 것"·"있네 부분"처럼 한 마디의 끝(문장 끝
    # 어미)과 다음 마디의 낱말을 이은 말이 나왔다(166 이어 살기 씨앗 13, 2000→2500걸음: 내 말 17개 중 4개). 아이의 새 말은 전에 한
    # 말 하나에서 바뀐 것이고(Lieven 외 2003 — 162), 따라 하기도 남의 한 마디에서 한다(159). 그래서 기억에서 꺼내 말할 때도 한 마디만:
    # 그 낱말이 든 마디(없으면 마디마다) 중 가장 길게 나오는 것.
    def _sentences(self, text):
        """한 차례 말·글을 마디로(끝 문장부호 뒤에서 나눔)."""
        return [s_ for s_ in re.split(r"(?<=[.!?？。])\s+", str(text or "")) if s_.strip()]

    # 기억에서 꺼내 하는 말도 쉼으로 갈리는 한 토막에서, 사이의 낱말을 건너뛰지 않고(진행기록 171): 169로 바로 따라 하는 말을
    # 들은 말의 이어진 한 토막으로 하자, 기억한 말(들은 말·읽은 글)을 꺼내 하는 내 말에도 같은 일이 보였다 — 3000걸음 기억에서
    # '사전'에 대해 들은 말 12개로 낼 말 중 10개가 사이 낱말을 건너뛴 것("사전 거" ← "사전은 많은 단어들을 알려줄 거야",
    # "내파일은 곳 사전" ← "…관리하는 곳 같아 보이고, 사전 앱은…", "시계 눈 거" ← "시계가 알려주네, 지금 네 눈은 160걸음을
    # 건너뛴 거야"). 아이가 들은 말을 다시 낼 때 빠뜨리는 건 문법 조각이고 뜻을 실은 낱말은 드물게 빠뜨린다(Gerken 외 1990 — 169),
    # 들은 말은 쉼으로 갈리는 덩어리로 듣는다(Hirsh-Pasek 외 1987 — 169). 그래서 기억에서 꺼내 말할 때도: 쉼표 따위로 갈리는 토막
    # 하나에서(그 낱말이 든 토막, 없으면 토막마다 — 가장 길게 나오는 것), 아직 낼 수 없는 낱말이 끼면 거기서 끊긴 토막 안에서만.
    # 읽은 설명처럼 그 낱말이 글에 없으면 그 낱말 + 토막 하나. 한 군데만 바꾸는 것(162)은 그대로.
    def _phrases(self, text):
        """한 차례 말·글을 쉼으로 갈리는 토막으로(마디를 나눈 뒤 쉼표·쌍반점·말줄임에서)."""
        out = []
        for s_ in self._sentences(text):
            out += [p_.strip() for p_ in re.split(r"[,，;；…]+", s_) if p_.strip()]
        return out

    def _reproduce_one(self, text, word=None, **kw):
        """기억한 말에서 한 토막만 골라 입으로 낼 때 나오는 말(위): 그 낱말이 든 토막(없으면 토막마다) 중 가장 긴 것(같으면 앞)."""
        parts = self._phrases(text)
        if len(parts) <= 1:
            return self._reproduce(text, word, **kw)
        m = self._language()[0]
        withw = [s_ for s_ in parts if word and word in m.segments(s_)]
        best = None
        for s_ in (withw or parts):
            r = self._reproduce(s_, word, **kw)
            if r and (best is None or len(r.split()) > len(best.split())):
                best = r
        return best

    def _utterance_with(self, text, word):
        """그 사람의 한 차례 말에서 그 낱말이 든 마지막 마디(없으면 그대로)."""
        if not text or not word:
            return text
        m = self._language()[0]
        parts = self._sentences(text)
        for s_ in reversed(parts):
            if word in m.segments(s_):
                return s_
        return text

    # 바로 따라 하는 말은 들은 말의 이어진 한 토막에서(진행기록 169): 165까지는 말해 본 조각만 남긴 뒤 그 차례에서 이어진 것을
    # 따라 해서, 들은 말에선 떨어져 있던 낱말이 붙어 나왔다 — "물건 거"(← "돈과 물건, 일하는 거 다 중요해!"), "그림 눈"(← "그림이나
    # 영상들이 너의 눈을"), "것 과정"(← "모든 것이 새로운 지식과 경험을 쌓아가는 과정이야"), "시계 모두"(← "시계까지, 모두 다양한")
    # (168 이어 살기 씨앗 13, 2500→3000걸음: 따라 한 말 22개 중 11개). 두 살 아이(23~30개월)가 들은 말을 따라 할 때 빠뜨린 것은
    # 거의 다 가볍게 소리 나는 문법 조각이었고 뜻을 실은 낱말을 빠뜨리는 일은 드물었다 — "힘준 내용어는 남고 약한 기능 형태소는
    # 빠졌다"(Gerken·Landau·Remez 1990, Developmental Psychology 26:204–216 — 요약으로 읽음). 아이는 들은 말에서 쉼으로 갈리는
    # 마디(절)를 한 덩어리로 듣는다(7~10개월 — Hirsh-Pasek 외 1987, Cognition 26:269, doi:10.1016/s0010-0277(87)80002-1 — 초록만).
    # 그래서 바로 따라 할 땐: 그 낱말이 든 쉼(쉼표 따위) 사이 한 토막에서, 끝부분(문법 조각)은 말해 본 것만 남기되 사이의 낱말은
    # 건너뛰지 않음 — 아직 낼 수 없는 낱말이 끼면 거기서 끊김.
    def _phrase_with(self, text, word):
        """그 낱말이 든 마지막 마디에서 그 낱말이 든 마지막 토막(쉼표·쌍반점·말줄임 사이 — 없으면 그 마디)."""
        s_ = self._utterance_with(text, word)
        if not s_ or not word:
            return s_
        m = self._language()[0]
        parts = [p_ for p_ in re.split(r"[,，;；…]+", str(s_)) if p_.strip()]
        for p_ in reversed(parts):
            if word in m.segments(p_):
                return p_.strip()
        return s_

    # 물음 틀은 끝이 올라간 그 마디에서, 그 낱말 자리부터 마디 끝까지(진행기록 173): 전엔 물음꼴로 들은 사람 말 한 차례를
    # 통째로 틀로 삼아서(두세 마디가 한 틀), LLM 부모처럼 길게 말하는 사람에게선 같은 틀을 두 번 듣는 일이 없었다 — 3000걸음
    # 동안 들은 물음 틀 28개가 모두 한 번씩이라 물음 틀로 물은 적이 한 번도 없음(잰 것 171 이어 살기). 아이의 첫 물음은 입력에
    # 자주 나오는 짧은 덩어리(물음말 + 풀이말)에서 나오는 작은 틀이고, 어떤 물음을 먼저 익히는지는 그 덩어리를 얼마나 자주
    # 들었는지가 복잡함보다 잘 맞혔다(Rowland·Pine·Lieven·Theakston 2003, J Child Lang 30:609–635,
    # doi:10.1017/S0305000903005695 — 웹 도구의 요약으로 읽음: 일찍 익힌 덩어리는 입력에 평균 103번, 늦게 익힌 것은 23번).
    # 물음의 억양은 그 마디에 얹히고(5~9개월에 가림 — Frota 외 2014), 아기는 마디를 한 덩어리로 듣는다(Hirsh-Pasek 외 1987 —
    # 169). 한국어 물음은 마디 끝(풀이말 끝)에서 물음이 된다. 그래서: 물음꼴로 들은 마디(끝이 '?') 안에서, 그 낱말 자리부터
    # 마디 끝까지를 틀로 익히고, 그 앞말을 하나씩 더 붙인 것들도 함께 센다(같이 되풀이되는 것만 쓰임 — UNIT_AFTER 그대로).
    def _question_frames_in(self, text, word):
        """물음꼴로 들은 마디에서 익히는 물음 틀들: 끝이 '?'인 마디 중 그 낱말이 든 마지막 것에서, 그 낱말(마지막 자리)부터
        마디 끝까지 — 그리고 그 앞말을 하나씩 더 붙여 마디 처음까지. 그런 마디가 없으면 []."""
        if not text or not word:
            return []
        m, f = self._language()
        for s_ in reversed(self._sentences(text)):
            if not str(s_).rstrip().endswith(("?", "？")):
                continue
            segs_ = m.segments(s_)
            at = [k for k, x in enumerate(segs_) if x == word]
            if not at:
                continue
            i = at[-1]
            return [f.frame_of(segs_[j:], word) for j in range(i, -1, -1)]
        return []

    def _usable_question_frames(self):
        """물을 때 쓸 수 있는 틀: 물음꼴로 되풀이해 들은 틀(조각처럼 UNIT_AFTER번 — 한 번 들은 꼴을 바로 쓰지 않음) 중
        빈자리 밖 조각을 다 말할 수 있는 것."""
        m, f = self._language()
        names = self._sayable_names()
        return [fr for fr in f.question_frames()
                if f.asked_heard.get(fr, 0) >= self.UNIT_AFTER
                and all(self._sayable(p, f, names) for p in fr.split() if p != "_")]

    # 물음 틀의 빈자리엔 그 틀의 낱말 자신을 넣지 않는다(진행기록 180): 'X이 뭐야?'에서 '뭐'는 묻는 말이지 빈자리에 들어오는
    # 것이 아니다 — 그 틀을 익힌 물음들의 빈자리엔 늘 다른 낱말이 들어 있었다(틀은 들은 물음에서 그 낱말 자리를 비워 만든 것 —
    # 173). 아이가 전에 한 말의 틀에 바꿔 넣은 것도 주로 이름말이었다(Lieven 외 2003 — 162, 초록만). 전엔 눈길이 '뭐'에 가면
    # "뭐이 뭐야?"라고 물었다(잰 것 178 이어 살기, 씨앗 13, 2000→3000걸음).
    def _question_frames_for(self, word):
        """그 낱말로 물을 때 쓸 수 있는 물음 틀(위): 쓸 수 있는 틀 중 그 낱말이 틀의 낱말로 들어 있지 않은 것."""
        w_ = {word, str(word).rsplit(".", 1)[0]} - {None, ""}
        return [fr for fr in self._usable_question_frames() if not (w_ & set(fr.split()))]

    def _heard_sayable(self, word, given=None):
        """그 낱말에 대해 들은 말 중 따라 할 수 있는 것(따라 하면 나오는 말을 'said'로). given: 이 주고받음에서 이미 받아들여진
        낱말 — 주면 새것이 있는 말만(진행기록 155)."""
        out = []
        for r in self._heard_about(word):
            said = self._reproduce_one(r.get("text"), word, own=True)
            if said and (given is None or self._informative(said, given)):
                out.append(dict(r, said=said))
        return out

    # ───────────── 들은 말에 반응하기(2026-12-08 사용자가 정한 방향) ─────────────
    # 사람 말을 들으면 그 말 속 낱말로 눈길이 간다(타고남 — 같이 보기). 할 수 있는 반응(language_learning.OPTIONS):
    # 하던 대로(그냥), 그 낱말에 몸 동작 하나(몸:…), 말하기(말:… — 무엇을 칠지는 기억에서: 읽은 것·들은 것·들은 말 따라 하기·
    # 들어 본 묻는 말투·'몰라'), 그 낱말을 화면에 띄우러 가기(찾아보기 — 그 말투 뒤에 그게 화면에 보일 때 좋아한 걸 겪은
    # 뒤에만). 어느 걸 할지는 그 말투에서 겪은 결과로 고른다. 정해 둔 '찾기·대답·그냥 듣기'는 없다.
    # 한 사람과 주고받는 동안(그 사람이 좋다·아니다 하거나 오래 반응이 없을 때까지) 한 반응을 다 적어 두었다가, 반응이 오면
    # 모두에 그 결과를 나눠 준다(결과가 늦게 와도 그 사이 한 것들이 배움). 좋아할 때 그 낱말이 화면에 있었으면 그 말투에
    # '찾아보기'가 통한 것으로도 겪는다(무엇이 좋았는지 알아챔).
    BODY_ACTIONS = {"몸:읽기": "read", "몸:누르기": "follow", "몸:뒤로": "back", "몸:찾기 칸": "search",
                    "몸:실행": "run", "몸:처음 화면": "home", "몸:글자 치기": "type"}

    def _hear_utterance(self, text, source, env=None, point=None):
        """사람 말을 듣는다: 조각으로 나누고, 말투를 알아보고, 그 말 속 낱말로 눈길이 가고, 반응을 고른다(배운 만큼).
        point: 사람이 말하며 가리킨 것(화면의 이름) — 눈길이 가리킨 쪽으로 간다(같이 보기, 타고남 — 다시 짜기 ④).
        사람 말을 한 차례 들을 때마다 새로 안 게 있었나 센다(이야기에 익숙해짐 — 진행기록 149)."""
        out = self._hear_body(text, source, env, point)
        if source in self.PERSON_SOURCES:
            self._note_talk_turn()
        return out

    def _hear_body(self, text, source, env=None, point=None):
        """_hear_utterance의 몸통(위)."""
        import language_learning as ll
        m, f = self._language()
        m.observe(text)
        seen_names = self._seen_names()
        m.add_names(seen_names)                     # 겪어서 아는 이름은 통째로 알아듣는다
        segs = m.segments(text)
        f.observe_utterance(segs)
        f.hear_units(segs)                          # 들은 조각(되풀이해 들으면 말할 수 있게 됨 — 진행기록 135)
        # 받침 소리 뒤 끝부분은 어디서 들었든 같은 소리 규칙이라 사람 말에서도 배운다.
        self._speech.observe_sounds(segs)
        env_ = env if env is not None else getattr(self, "_env", None)
        things = set(getattr(self, "read_pages", {}) or {}) | set(getattr(getattr(env_, "source", None), "vocab", ()) or ())
        pend_ = getattr(self, "pending_utterance", None) or {}
        # 무엇에 대한 말인가(눈길) — 사람 아기가 하는 대로(진행기록 143). 처음 듣는 말을 무엇과 짝지을지는 말한 사람이
        # 가리키는 것·같이 보고 있는 것에서 찾는다: 16~19개월 아기는 말한 사람이 보는 것을 그 이름으로 삼았고(Baldwin 1991),
        # 18~20개월은 말한 사람이 그것을 가리키는 낌새가 있을 때만 말과 물건을 짝지었다(Baldwin 외 1996). 그래서 차례는
        # 가리킨 것 → 하던 이야기 → 같이 보고 있는 것 → (바로 이어 한 말이면) 하던 이야기 → 내가 보던 것 → 겪어서 아는 것(본 이름·읽은 것)
        # → 익은 부탁 말투의 그 자리 → 여러 번 들으며 맞춘 것. 어느 것도 아니면 무엇에 대한 말인지 모른다: 찾으러 가거나 궁금해하지 않고 그때 같이 있던
        # 것을 모아 둔다 — 12·14개월 아기는 한 번에 정하지 않고 여러 번 들으며 짝을 알아냈다(Smith & Yu 2008). 전엔 같이
        # 보는 것을 주고받는 중에만 보고, 아니면 말 속에서 가장 드문 낱말로 눈길이 갔다('…사전이 보이네. 마치 마법 같은
        # 곳 같아!' → '마치'를 붙잡고 되풀이해 물음 — LLM 부모로 재 봄). 좋다·아니다로 겪어 온 반응 말은 가리키는 말이 아니다.
        cands = [s_ for s_ in segs if not f.reaction_word(s_)]
        # 혼자 서지 못하는 조각(줄기 '있'·'보이' — 166)은 낱말이 아니라 눈길이 가지 않는다(진행기록 168)
        content = [s_ for s_ in cands if not s_.startswith("~") and not self._bound_piece(s_)]
        if not content:
            return {"say": "…", "source": "반응 말만 들음", "mind": "무엇에 대한 말인지 없음"}
        waiting = bool(pend_.get("word") and pend_.get("source") == source and source in self.PERSON_SOURCES)
        same_exchange = waiting and self.lived - pend_.get("tick", self.lived) < self.UTTERANCE_PATIENCE
        # 하던 이야기의 그것: 주고받는 중이면 그 낱말, 아니면 그 사람이 방금 '맞아·아니야'로 끝낸 이야기(바로 이어 한 말)
        topic, right_after, invited, my_turn = None, False, False, False
        if waiting:
            topic = pend_["word"]
            right_after = self.lived - pend_.get("tick", self.lived) <= self.UPTAKE_STEPS
            last_did = (pend_.get("did") or [[None, None]])[-1]
            invited = bool(last_did) and last_did[1] in (ll.SAY_ASK, ll.SAY_DUNNO)   # 내가 묻거나 모른다고 함 — 대답을 기다림
            my_turn = (bool(last_did) and str(last_did[1] or "").startswith("말:")
                       and bool(pend_.get("said")))                                # 내가 방금 무언가 말함
        elif source in self.PERSON_SOURCES:
            lt = getattr(self, "_last_topic", None)
            if lt and lt[1] == source and self.lived - lt[2] <= self.UPTAKE_STEPS:
                topic, right_after, invited = lt[0], True, True
        question = str(text).rstrip().endswith(("?", "？"))
        view = self._in_view(env_)
        stems = view | {n.rsplit(".", 1)[0] for n in view if n and "." in n}
        shown = [s_ for s_ in content if s_ in stems]
        mine_at = {(getattr(self, "current_goal", None) or {}).get("word"), getattr(env_, "focus", None)} - {None, ""}
        mine_at |= {str(n).rsplit(".", 1)[0] for n in mine_at if "." in str(n)}
        mine = [s_ for s_ in content if s_ in mine_at]
        names_in = any(s_ in seen_names for s_ in cands)
        word, how, about_mine = None, None, False
        # 익은 부탁 말투로 들리는 자리(그 사람이 그것을 두고 무엇을 바라는지 알아들음 — 아래 '익은 말투')
        acted = [c for c in content if f.acted_on(" ".join("_" if s_ == c else s_ for s_ in segs))]
        # 그중 부탁 말투: 그 자리의 것에 몸으로(찾기·몸 동작) 해 보고 통한 말투('과일 열어 봐'). 말로만 대답해 본 말투(설명을
        # 듣고 '몰라' 해 본 말 같은 것)는 부탁이 아니다 — 154에서 따라 하기가 줄자 알려 주는 말 자체에 '몰라'가 통한 적이 생겨,
        # '몰라' 바로 뒤에 이어 준 설명을 새 이야기로 들었음(round119 시험 12b).
        asked_to = [c for c in acted
                    if f.acted_on(" ".join("_" if s_ == c else s_ for s_ in segs), only=(ll.SEEK,) + ll.BODY)]
        # 그 사람이 내 차례 바로 뒤에 하던 이야기를 새 말로 이어 갔나(받아 줌 — 아래). 눈길이 어디로 가든 그 사람이 한 일이다.
        continued = bool(same_exchange and topic and topic in content
                         and not self._says_again(segs, text, pend_.get("text"))
                         and self.lived - pend_.get("tick", self.lived) <= self.UPTAKE_STEPS)
        # 내가 방금 한 말의 낱말을 그 사람이 받아 말했나(157): 엄마는 아기가 따라 한 낱말을 받아 되풀이해 주었다 — 문장 끝에
        # 두기도, 새 낱말이면 그대로 되돌려 주기를 더(Olson & Masur 2012). 그 사람이 내 말을 받아 이어 간 것이고, 그 말은 내가 한
        # 그것에 대한 말이다.
        said_w = set(self._word_seq(pend_.get("said"))) if (same_exchange and my_turn) else set()
        took_mine = bool(said_w & set(content)) and not self._says_again(segs, text, pend_.get("text")) \
            and self.lived - pend_.get("tick", self.lived) <= self.UPTAKE_STEPS
        # 이야기에 익숙해짐(진행기록 149 — _talk_bored): 이미 마주친 것은 사람이 또 말해도 눈길이 가지 않는다. 가리킨 것, 내가
        # 하던 일의 그것, 처음 마주친 것에는 간다. 같은 낱말에 익숙해짐(151 — _tired_words): 그 낱말만.
        # 익숙해져도 내가 하던 일(스스로 잡았거나 부탁받은 일)의 그것엔 눈길이 간다. 화면에서 내 눈길이 가 있던 것은 빼지 않는다:
        # 할 일 없이 주고받는 동안엔 그 사람이 말한 것에 눈길이 가 있어서(_computer_focus — 같이 보기) 늘 하던 이야기의 그것이라,
        # 빼 주면 하던 이야기에 익숙해질 수가 없다(151 씨앗 13 — '미니'를 14번 연달아, 149의 익숙해짐도 거의 안 일어남).
        goal_at = {(getattr(self, "current_goal", None) or {}).get("word")} - {None, ""}
        goal_at |= {str(n).rsplit(".", 1)[0] for n in goal_at if "." in str(n)}
        bored = source in self.PERSON_SOURCES and self._talk_bored()
        tired = self._tired_words(content, source) - goal_at
        fam = (self._familiar() - goal_at if bored else set()) | tired
        # 문법 낱말처럼 들리는 것엔 눈길이 덜 감(174): 짧고 그 말의 다른 조각보다 더 여러 이야기에서 들은 것 — 아래 _background_pieces
        fam |= self._background_pieces(content, segs) - goal_at - {topic}   # 하던 이야기의 그것은 바탕이 아님
        att, topic_att = content, topic
        if fam:
            att = [s_ for s_ in content if s_ not in fam]
            topic_att = None if topic in fam else topic
            shown = [s_ for s_ in shown if s_ not in fam]
            mine = [s_ for s_ in mine if s_ not in fam]
        skipped = bool(topic) and topic in fam       # 하던 이야기의 그것에 익숙해져 눈길이 안 감
        acted_att = [c for c in acted if c not in fam]
        if point:
            # 가리키며 말했다: 그 말 속 낱말보다 가리킨 것으로 눈길이 간다('이거 열어 봐' + 손짓). 이름은 화면에 보이는 대로
            # 끝(확장자)을 뗀 것으로 마음에 둔다(다른 부탁에서 그것을 부르던 대로).
            word, how = str(point).rsplit(".", 1)[0] or str(point), "가리킴"
        elif topic_att and topic_att in att:
            word, how = topic_att, "하던 이야기"
        elif took_mine and [s_ for s_ in att if s_ in said_w]:
            # 하던 이야기의 그것은 없고 내가 방금 한 말의 낱말을 그 사람이 받아 말함: 그것에 대한 말(157)
            word, how = f.content_word([s_ for s_ in att if s_ in said_w], self._known_words(), things), "내가 한 말"
        elif shown:
            word, how = f.content_word(shown, self._known_words(), things), "같이 보는 것"
        elif topic_att and right_after and invited and not question and not asked_to:
            # 내가 묻거나 모른다고 한 바로 뒤에 그 사람이 이어 한 말은, 그것을 다시 말하지 않아도 하던 이야기의 그것이다 —
            # 물은 것에 대한 대답·설명('사과가 뭐야?' → '몰라' → '빨갛고 둥근 과일. 나무에서 열린다.' — 아는 낱말이 들어
            # 있어도). '맞아·아니야'에 바로 이어 한 말도(Tomasello & Akhtar 1995, 진행기록 142). 묻는 말(끝이 올라감)이나 익은
            # 부탁 말투('과일 열어 봐')는 새 이야기로 본다(전엔 컴퓨터에서 본 이름이 들어 있으면 새 이야기로 봤다 — 143에서 바꿈).
            word, how = topic_att, "하던 이야기"
        elif topic_att and right_after and my_turn and question and not names_in and not acted:
            # 내가 무언가 말한 바로 뒤에 그 사람이 끝을 올려 물었는데 그 물음에 그것만의 것(가리킨 것·같이 보는 것·아는 이름·
            # 익은 부탁 말투)이 없으면 내가 한 말에 대한 물음이다('뭐라고?' — 진행기록 143). 내가 한 말을 다시 해 볼 수 있다.
            word, how = topic_att, "내 말에 대한 물음"
            about_mine = True
        elif mine:
            # 내가 하던 일의 그것·내 눈길이 가 있던 것을 그 사람이 말함: 아기가 보던 것에 어른이 이름을 붙이면 그것으로
            # 짝지었다(Baldwin 1991 — 아기의 눈길을 따라 이름 붙이기)
            word, how = f.content_word(mine, self._known_words(), things), "내가 보던 것"
        if word is None:
            known = [s_ for s_ in att if s_ in seen_names]
            if known:
                word, how = f.content_word(known, self._known_words(), things), "아는 것"
        if word is None and acted_att:
            # 익은 말투로 그 사람이 무엇을 바라는지 알아들음('_ 찾아줘'·'_ 적어 줘'에서 해 보고 통한 적이 있음) — 그 자리의 것이
            # 눈앞에 없어도 그것을 두고 하는 말이다(Tomasello & Barton 1994)
            word, how = f.content_word(acted_att, self._known_words(), things), "익은 말투"
        if word is None:
            word = self._xsit_referent(att, stems)
            how = "여러 번 들으며 맞춘 것" if word else None
        if word is None:
            # 무엇에 대한 말인지 모른다: 찾으러 가거나 궁금해하거나 이야기로 붙잡지 않고(눈길이 가지 않음) 그때 같이 있던 것을
            # 모아 둔다. 들은 말 자체는 잊지 않는다(컴퓨터 강점 — 잊지 않음): 그 말 속 낱말에 대해 들은 것으로 남겨 두면,
            # 나중에 그것을 보거나 읽어 알게 됐을 때 그때 들은 말을 꺼낼 수 있다(나중에 맞춰 봄).
            # 익숙해진 이야기라 눈길이 안 간 것도 같다: 들은 것은 남기고 반응은 하지 않는다.
            self._xsit_note(content, stems)
            heard_w = f.content_word([s_ for s_ in cands if not self._bound_piece(s_)], self._known_words(), things)
            if heard_w:
                frame_h = f.frame_of(segs, heard_w)
                for fr_ in self._question_frames_in(text, heard_w):
                    f.note_question(fr_)              # 물음꼴로 들은 말투는 무엇에 대한 물음인지 몰라도 그 꼴을 익힌다(130·173)
                self._note_heard(heard_w, text, source, frame_h)
            # 사람이 곁에서 말했다(무엇에 대한 말인지 몰라도 사람이 있음 — 들은 낱말은 그 사람이 꺼낸 것)
            self._person_here(self.lived, [heard_w] if heard_w else [])
            if source in self.PERSON_SOURCES:
                self._attn_run = None             # 이번엔 아무것에도 눈길이 안 감: 같은 낱말에 연달아 가던 것이 끊김(151)
            if same_exchange:
                if skipped and continued:
                    self._credit_uptake(pend_)    # 익숙해져 눈길은 안 가도 그 사람은 내 차례를 받아 주었다
                else:
                    self._miss_uptake(pend_)      # 그 사람이 다시 말했는데 내 차례를 받아 준 게 아님(진행기록 146)
            if fam and len(att) < len(content):
                worn = [s_ for s_ in content if s_ in tired]
                if worn:
                    return {"say": "…", "source": "익숙한 이야기",
                            "mind": f"'{worn[0]}'에 {self.NO_NEW_AFTER}번 연달아 눈길이 가서 익숙해짐 — 그것엔 눈길이 가지 않음"}
                q = getattr(self, "_talk_quiet", None) or [0]
                return {"say": "…", "source": "익숙한 이야기",
                        "mind": f"새로 아는 게 없이 {q[0]}번 들어 익숙해짐 — 이미 마주친 것엔 눈길이 가지 않음"}
            return {"say": "…", "source": "무엇에 대한 말인지 모름",
                    "mind": "가리킨 것·같이 보는 것·아는 것이 없음 — 그때 같이 있던 것을 모아 둠"}
        if waiting and right_after and invited and word == topic:
            # 내가 모른다고 하거나 물었더니 그 사람이 곧바로 이어 준 말: 그 사람이 물어 온 말투에 오가는 답의 모양(설명의
            # 얼마만큼)을 적는다 — 전엔 세상이 붙인 '알려 줌' 표시로 했다(진행기록 142)
            self._note_answer_shape(pend_.get("frame"), word, text)
        f.hear_in(segs, word)                       # 이 말은 그것에 대한 이야기에서 들음(조각마다 — 바탕 듣기, 174)
        carried = f.carried
        frame = f.frame_of(segs, word)
        for fr_ in self._question_frames_in(text, word):
            # 물음꼴로 들음(끝이 올라가는 말 — 아기도 억양으로 가린다): 물음 틀은 이렇게 들은 틀에서만(진행기록 130),
            # 끝이 올라간 그 마디에서(173)
            f.note_question(fr_)
        g = self.current_goal or {}
        for d_ in (pend_, g):
            # 같은 말을 새로 나눠 들었다(끝부분을 알게 됨): 기다리던 말·하던 일도 지금 말투로 알아본다
            if isinstance(d_.get("frame"), str) and f.current(d_["frame"]) != d_["frame"]:
                d_["frame"] = f.current(d_["frame"])
        if f.carried != carried:
            self._clog(f"🔤 같은 말을 새로 나눠 들음: '{f.carries[-1][0]}' → '{frame}' (전에 겪은 것 이어받음)")
        self._person_here(self.lived, [word])
        heard_name = next((s_ for s_ in segs if s_ == word or (isinstance(s_, str) and s_.split(".")[0] == word)), word)
        # 앞 차례의 결과를 먼저 배우고 나서 고른다(진행기록 146 — 전엔 고른 뒤에 배워서 한 차례씩 늦었다).
        if same_exchange:
            if (word == pend_.get("word") and not self._says_again(segs, text, pend_.get("text"))
                    and self.lived - pend_.get("tick", self.lived) <= self.UPTAKE_STEPS) or (skipped and continued) \
                    or took_mine:
                # 내 차례 바로 뒤에 하던 이야기를 새 말로 이어 갔다: 받아 줌(③). 같은 말을 되풀이한 건 내가 한 걸 받은 게
                # 아니다(귀띔을 안 따르면 사람은 같은 귀띔을 되풀이함) — 앞에 말을 붙여 되풀이한 것도('바탕화면으로 가 봐' →
                # '응, 바탕화면으로 가 봐', 진행기록 139). 익숙해져 눈길이 다른 데로 갔어도 그 사람이 이어 간 것은 받아 준 것.
                self._credit_uptake(pend_)
            else:
                self._miss_uptake(pend_)          # 그 사람이 다시 말했는데 내 차례를 받아 준 게 아님
        elif pend_:
            self._end_exchange(None)              # 다른 사람이 말하거나 오래 지남: 앞의 주고받음은 반응 없이 끝
        # 반응 고르기(그 말투에서 겪은 결과로) — 지금 들은 말은 아직 '들은 것'에 넣기 전
        # 이 주고받음에서 받아 준 내 말(155)과 물음 칸에서 그 사람과 나눈 것(156) — 이미 둘이 아는 것
        given_ = set(pend_.get("given") or ()) if same_exchange else set()
        if source in self.PERSON_SOURCES:
            sh_ = getattr(self, "_talk_shared", None) or {}
            if sh_.get("source") == source and self.lived - sh_.get("tick", -10 ** 9) <= self.UTTERANCE_PATIENCE:
                given_ |= set(sh_.get("words") or ())
        allowed = self._responses_for(word, frame, text, given=sorted(given_) or None)
        if about_mine and pend_.get("said") and ll.SAY_AGAIN not in allowed:
            allowed.append(ll.SAY_AGAIN)          # 방금 내가 한 말이 있다: 다시 해 볼 수 있음(언제 통하는지는 겪어서)
        option = f.choose(frame, allowed=allowed, heard=True)
        if source in self.PERSON_SOURCES and option in self.BODY_ACTIONS:
            self._note_guidance(env_, frame, word, text)    # 하던 일 중에 들은 말을 몸으로 따라 함: 들은 자리와 같이(⑥)
        if same_exchange:
            pend = pend_                                 # 같은 사람과 주고받는 중(그 사람이 또 말함)
        else:
            pend = {"did": [], "source": source, "since": self.lived}
        pend.update({"frame": frame, "word": word, "option": option, "tick": self.lived, "text": text,
                     "source": source})
        pend.setdefault("did", []).append([frame, option])
        self.pending_utterance = pend
        self._wonder(word)
        if source in self.PERSON_SOURCES:
            self._note_attention_run(word)            # 같은 낱말에 연달아 눈길이 갔나(151)
        reply = self._do_response(option, word, frame, source, env, text, heard_name)
        # 들은 말은 모두 그 낱말에 대해 들은 것으로 남긴다(어떤 말투로 들었는지도) — 나중에 말할 거리
        self._note_heard(word, text, source, frame)
        belief = f.belief(frame)
        tops = sorted(((v, o) for o, v in belief.items() if o in allowed), reverse=True)[:3]
        gen_ = (f.values.get(f.GENERAL) or {}).get(option)
        mind = (f"틀 '{frame}' → {option} (겪은 것: " + ", ".join(f"{o} {v:.2f}" for v, o in tops) + ")"
                + (f" · 들은 말에 대체로: {gen_[0] / (gen_[0] + gen_[1]):.2f}" if gen_ else "")
                + (f" · 눈길: {how}" if how else ""))
        self._clog(f"🗣 '{text}' → {option}" + (f": {str(reply)[:30]}" if option.startswith("말:") else ""))
        return {"say": reply, "source": option, "mind": mind}

    def _responses_for(self, word, frame, text=None, given=None):
        """지금 할 수 있는 반응: 하던 대로, 몸 동작, 말(따라 할 수 있는 것이 있을 때), 찾아보기(그 말투에서 통한 걸 겪은 뒤).
        말은 다 기억에서 따라 하는 것이다: 방금 들은 말·그 낱말에 대해 읽은 것·들은 것, 들어 본 묻는 말투, 들어 본 '몰라'
        (진행기록 135 — 처음부터 넣어 두던 '낱말?'·'몰라'는 뺌). given: 이 주고받음에서 이미 받아들여진 낱말 — 읽은 것·들은 것·
        따라 하기는 그것 말고 새것이 있을 때만(진행기록 155)."""
        import language_learning as ll
        f = self._language()[1]
        given = given or ()
        out = [ll.JUST] + list(self.BODY_ACTIONS)
        if f.evidence(frame, ll.SEEK)[0] >= 1:
            out.append(ll.SEEK)
        read = self._reproduce_one(((getattr(self, "read_pages", {}) or {}).get(word) or {}).get("text"), word, own=True)
        if read and self._informative(read, given):
            out.append(ll.SAY_READ)
        if self._heard_sayable(word, given):
            out.append(ll.SAY_HEARD)
        # 바로 따라 하기: 따라 하면 나올 말(내 말 길이만큼 — 153)이 아직 배우는 중일 때만(154) — 눈길 간 낱말이 이미 내 말이면
        # 그 말 속에서 아직 배우는 낱말을 따라 함(157)
        echo = self._echo_text(word, text, given)
        if echo and self._in_progress(echo) and self._informative(echo, given):
            out.append(ll.SAY_ECHO)
        # 물음: 그 사람이 이 주고받음에서 그것을 받아 말해 주었으면(둘이 아는 것 — 155) 같은 것을 또 묻지 않음(진행기록 175).
        # 아이는 설명을 들으면 수긍하거나 새로 물었고, 설명이 아닌 말을 들으면 처음 물음을 다시 했다(Frazier·Gelman·Wellman 2009,
        # Child Dev 80:1592–1611 — 초록만; Chouinard 2007). 스스로 거는 말(156)은 이미 그렇게 함. 못 알아들었으면 다시 말하기(말:다시).
        if self._question_frames_for(word) and not ({word, str(word).rsplit(".", 1)[0]} & set(given)):
            out.append(ll.SAY_ASK)
        # '몰라'는 물음에 하는 대답(진행기록 161): 사람이 '몰라' 하는 걸 되풀이해 들은 뒤에야(135), 그리고 들은 말이 물음일 때만.
        # 아이의 첫 낱말은 대개 엄마가 그 낱말을 가장 자주 쓰던 자리에서 쓰였다 — 처음 쓰임은 자리에 묶여 있음(Harris·Barrett·Jones·
        # Brookes 1988, J Child Lang 15 — 네 쌍, 초록만). 아기가 '몰라'를 들은 건 묻고 나서 대답으로였다. 157 보탬 씨앗 13(860~910걸음):
        # LLM 부모가 걸음마다 말을 걸자 설명하는 말에도 '몰라'를 30번 넘게 했다(155로 새것 없는 말을 막자 늘 되는 '몰라'만 남음).
        if self._sayable_text("몰라") and str(text or "").rstrip().endswith(("?", "？")):
            out.append(ll.SAY_DUNNO)
        return out

    # 알맹이 없는 대답 — 겪어서 앎(진행기록 137). 전에는 '몰라'·'응'·'응?'이 아무것도 알려 주지 않는 말이라는 걸 처음부터
    # 넣어 뒀다. 이제는 서로 다른 것을 물었을 때 똑같이 돌아온 대답이면 그것에 대해 알려 주는 게 없는 말로 본다 — 사람 아이도
    # 말이 쓰이는 자리를 겪어서 뜻을 안다(무엇을 물어도 같은 대답은 그 무엇에 대한 말이 아님). 빈 말·소리 없음('…')은 들은 게 없음.
    GENERIC_AFTER = 2        # 서로 다른 것 이만큼을 물었을 때 같은 대답을 들었으면 알맹이 없는 대답 — 정해 둔 값(둘이면 벌써 그것에 대한 말이 아님)

    def _reply_words(self):
        """내가 물어서 들은 대답 -> 그 대답을 들은 것(물은 낱말)들. 걸음이나 들은 말 수가 바뀔 때만 다시 센다."""
        ha = getattr(self, "heard_answers", {}) or {}
        n = (sum(len(v or ()) for v in ha.values()), getattr(self, "lived", 0))
        c = getattr(self, "_reply_cache", None)
        if c is not None and c[0] == n and c[1] is ha:
            return c[2]
        idx = {}
        for w, recs in ha.items():
            for r in recs or ():
                if isinstance(r, dict) and "asked" in r and r.get("text"):
                    idx.setdefault(str(r["text"]).strip(), set()).add(w)
        self._reply_cache = (n, ha, idx)
        return idx

    def _empty_reply(self, text, idx=None):
        """들은 말이 그것에 대해 알려 주는 게 없나(위)."""
        t = str(text or "").strip()
        if not t or t == "…":
            return True
        idx = idx if idx is not None else self._reply_words()
        return len(idx.get(t, ())) >= self.GENERIC_AFTER

    def _heard_about(self, word):
        """그 낱말에 대해 남에게 들은 말(내가 한 말 빼고, 알맹이 있는 것 — 위 '알맹이 없는 대답'은 뺌)."""
        idx = self._reply_words()
        return [r for r in (getattr(self, "heard_answers", {}) or {}).get(word) or []
                if not self._empty_reply(r.get("text"), idx)]

    def _say_content(self, option, word, text=None, given=None):
        """말할 것: 그 반응의 기억에서 따라 함(들은·읽은 건 그대로, 따로 쓰는 말은 되풀이해 들은 것만 — 위 '말할 수 있는 것').
        (말, 들은 말이면 그 말을 어떻게 들었나). 말할 게 없으면 ('…', None). given: 이 주고받음에서 이미 받아들여진 낱말(155)."""
        import language_learning as ll
        f = self._language()[1]
        if option == ll.SAY_READ:
            return self._reproduce_one(((getattr(self, "read_pages", {}) or {}).get(word) or {}).get("text"), word, own=True) or "…", None
        if option == ll.SAY_HEARD:
            r = f.pick_heard(self._heard_sayable(word, given))
            return (r.get("said"), r.get("how") or "들음") if r else ("…", None)
        if option == ll.SAY_ECHO:
            # 들은 말 따라 하기(스스로 말할 땐 그 낱말) — 바로 따라 할 땐 내 말로 해 본 만큼까지만(진행기록 153), 그 말 속에서
            # 아직 배우는 낱말을(157)
            return self._echo_text(word, text, given or ()) or "…", None
        if option == ll.SAY_ASK:
            q, self._asked_frame = self._compose_question(word)
            return q or "…", None
        if option == ll.SAY_DUNNO:
            return ("몰라" if self._sayable_text("몰라") else "…"), None
        if option == ll.SAY_AGAIN:
            return ((getattr(self, "pending_utterance", None) or {}).get("said") or "…"), None   # 방금 내가 한 말 그대로
        return "…", None

    def _do_response(self, option, word, frame, source, env, text=None, heard_name=None):
        """고른 반응을 한다. 말이면 친 말을 돌려줌."""
        import language_learning as ll
        if option == ll.SEEK:
            if (self.current_goal or {}).get("word") not in (None, word):
                self._finish_goal(False, "새 말로 바뀜")
            self.current_goal = {"word": word, "since": self.lived, "from": source, "frame": frame}
            return word
        if option in self.BODY_ACTIONS:
            self._body_next = {"action": self.BODY_ACTIONS[option], "word": word, "heard": heard_name}
            return "…"
        if option.startswith("말:"):
            say, how = self._say_content(option, word, text, given=(getattr(self, "pending_utterance", None) or {}).get("given"))
            pend = getattr(self, "pending_utterance", None) or {}
            if how:
                pend["heard_how"] = how
            if say and say != "…":
                pend["said"] = say                    # 이 주고받음에서 내가 마지막으로 한 말(다시 해 볼 수 있게 — 진행기록 143)
                pend["asked"] = word if option == ll.SAY_ASK else None   # 물은 그것(받아 주면 둘이 아는 것 — 175)
            if option == ll.SAY_DUNNO:
                self._note_gap(word, source)
            if env is not None:
                self._say(env, say, to=source if source == "친구" else None, who=source, why=option)
            return say
        return "…"

    SELF_TALK = "(스스로 말함)"     # 스스로 말을 걸 때 무엇을 쳤나를 배우는 자리(들은 말투가 없을 때)
    # 혼잣말(다시 짜기 ⑥, 재설계안 3-1 아기 4): 규칙으로 넣지 않고 길만 열어 둔다. 일을 하다가 사람이 도와주며 한 말을
    # 듣고 몸으로 따라 했으면 그 말을 들은 자리(화면)와 같이 남겨 두고, 그 일이 됐는지도 적는다. 나중에 혼자 같은 종류의 일을
    # 하다 같은 종류의 화면에서 막히면 그때 됐던 말("내파일 열어 봐", "X 찾아봐")을 나한테 해 볼 수 있다. 할지(말:들은 것)·말지(그냥)는
    # 해 보고 그 일을 해냈나로 배운다. 처음엔 소리 내서(기록·채팅에 보임), 같은 말투로 INNER_AFTER번 해내면 속으로
    # (어른이 이끌던 말 → 소리 내는 혼잣말 → 속말 — 2009 책).
    # (처음엔 그 자리와 상관없이 몸 동작이 통했던 아무 말투에 하던 일의 낱말을 넣어 말했다 — 그러면 보이지도 않는 걸
    # 누르라고 하는 식이라 도움이 안 되고(씨앗 7·13, 2000걸음: 해낸 일 42 → 31), 바탕화면에 덜 가게 돼 씨앗 7은 3000걸음
    # 안에 파일을 한 번도 안 열었다. 그래서 그 자리에서 실제로 도움이 됐던 말만 하게 바꿈 — 2026-12-14)
    PRIVATE = "(혼자 하다 막힘)"
    INNER_AFTER = 5            # 같은 말투의 혼잣말로 이만큼 해내면 소리 없이 속으로 — 정해 둔 값(연구는 '점점 속으로'까지)
    PRIVATE_AFTER = 5          # 그 일을 시작하고 이만큼 걸었는데도 길이 안 떠오를 때 '막혔다'로 봄 — 정해 둔 값

    def _private_state(self):
        st = getattr(self, "private_state", None)
        if not isinstance(st, dict):
            st = self.private_state = {}
        st.setdefault("done", {})
        st.setdefault("aloud", 0)
        st.setdefault("inner", 0)
        st.setdefault("heard", {})                   # 자리(화면) → 그 자리에서 일하다 듣고 따라 한 사람 말들
        st.setdefault("next_id", 1)
        return st

    def _note_guidance(self, env, frame, word, text):
        """하던 일을 하는 중에 사람이 한 말을 몸으로 따라 했다: 그 말을 들은 자리(화면)와 같이 적어 둔다(⑥). 그 일이
        됐는지는 일이 끝날 때 적는다(_private_outcome). 그 말 속 낱말이 하던 일의 그것이면 '그 일'로, 아니면 그 이름 그대로
        (가는 길에 누른 것 — '내파일')."""
        g = self.current_goal or {}
        scr = getattr(env, "screen", None) if env is not None else None
        if not g.get("word") or scr is None or not isinstance(frame, str) or "_" not in frame.split():
            return
        st = self._private_state()
        slot = "goal" if str(word).rsplit(".", 1)[0] == str(g["word"]).rsplit(".", 1)[0] else word
        kinds = self._kinds_for(g)
        rows = st["heard"].setdefault(self._node_of(scr), [])
        e = next((r for r in rows if r["frame"] == frame and r["slot"] == slot and r["kinds"] == kinds), None)
        if e is None:
            e = {"id": st["next_id"], "frame": frame, "slot": slot, "kinds": kinds, "ok": 0, "fail": 0}
            st["next_id"] += 1
            rows.append(e)
        e["text"], e["tick"] = text, self.lived
        ids = g.setdefault("heard_ids", [])
        if e["id"] not in ids:
            ids.append(e["id"])

    def _guidance_here(self, w, sg):
        """지금과 같은 종류의 화면(바탕화면·폴더·사전 글 …)에서 같은 종류의 일을 할 때 사람이 도와주며 한 말 중 그 일이
        됐던 것과 그 말투에 통한 몸 동작. 통한 정도를 겪은 만큼 뽑아 봐서 고름(늘 같은 말만 하지 않게). 가는 길에 누른
        이름이면 지금 보일 때만. (적어 둔 것, 몸 동작, 넣을 낱말) 또는 None.
        (처음엔 똑같은 화면(제목까지)에서 들은 말만 떠올렸다 — 사전 3000걸음 씨앗 7·13에서 막힌 때 중 그 화면엔 들은 게
        없고 같은 종류의 다른 화면엔 있던 때가 158·247번이라 같은 종류의 화면으로 넓힘, 2026-12-15)"""
        st = self._private_state()
        kind = str(getattr(w.screen, "kind", "") or "")
        rows = [r for node, rs in st["heard"].items() if node.split(":", 1)[0] == kind for r in rs]
        if not rows:
            return None
        kinds = self._kinds_for(sg)
        view = self._in_view(w)
        view = view | {n.rsplit(".", 1)[0] for n in view if n and "." in n}
        f = self._language()[1]
        best = None
        for e in rows:
            if e.get("kinds") != kinds or e.get("ok", 0) < 1:
                continue                                 # 다른 종류의 일이었거나, 그 말을 듣고도 그 일이 된 적이 없다
            fill = sg["word"] if e["slot"] == "goal" else e["slot"]
            if e["slot"] != "goal" and fill not in view:
                continue
            for opt in self.BODY_ACTIONS:
                g_, b_ = f.evidence(e["frame"], opt)
                if g_ >= 1 and g_ > b_:
                    # 그 말로 해낸 비율 × 그 몸 동작이 통한 비율(운으로 안 뽑음 — 136)
                    pick = ((e["ok"] + 1.0) / (e["ok"] + e.get("fail", 0) + 2.0)) * ((g_ + 1.0) / (g_ + b_ + 2.0))
                    if best is None or pick > best[0]:
                        best = (pick, e, opt, fill)
        return best[1:] if best else None

    def _private_guide(self, w, sg):
        """혼자 하다 막혔다(⑥): 사람이 하던 말을 나한테 해 볼까. 하면 그 말에 겪은 대로 할 몸 동작, 안 하면 None."""
        import language_learning as ll
        word = sg.get("word")
        if not word or self.lived - max(sg.get("since") or self.lived, sg.get("private_tick") or 0) < self.PRIVATE_AFTER:
            return None                              # 아직 막힌 게 아니다(막 시작함·방금 혼잣말하고 해 보는 중)
        guide = self._guidance_here(w, sg)
        if guide is None:
            return None                              # 이런 화면에서 이런 일을 하다 도움 받아 된 적이 아직 없다
        entry, opt, fill = guide
        frame = entry["frame"]
        text = ll.SpeechLearner.render([fill if t == "_" else t for t in frame.split()])
        here = (getattr(w.screen, "kind", None), getattr(w.screen, "title", None))
        last = getattr(self, "_private_last", None) or {}
        if last.get("here") == here and last.get("word") == word:
            return None                              # 같은 자리에서 같은 일로 또 혼잣말하진 않는다(화면이 바뀌면 다시)
        f = self._language()[1]
        choice = f.choose(self.PRIVATE, allowed=[ll.SAY_HEARD, ll.JUST])
        sg.setdefault("private", [])
        if choice != ll.SAY_HEARD:
            if [self.PRIVATE, ll.JUST] not in sg["private"]:
                sg["private"].append([self.PRIVATE, ll.JUST])
            return None
        st = self._private_state()
        inner = st["done"].get(frame, 0) >= self.INNER_AFTER
        self._private_last = {"text": text, "here": here, "word": word}
        sg["private_tick"] = self.lived
        for k in ([self.PRIVATE, ll.SAY_HEARD], [frame, opt]):
            if k not in sg["private"]:
                sg["private"].append(k)
        sg.setdefault("private_frames", [])
        if frame not in sg["private_frames"]:
            sg["private_frames"].append(frame)
        sg.setdefault("private_ids", [])
        if entry["id"] not in sg["private_ids"]:
            sg["private_ids"].append(entry["id"])
        if inner:
            st["inner"] += 1
            self._clog(f"💭 속으로: {text}")
        else:
            st["aloud"] += 1
            self._clog(f"🗨 혼잣말: {text}")
            self._say_private(text)
        w.focus = fill
        return self.BODY_ACTIONS[opt]

    def _say_private(self, text):
        """소리 내는 혼잣말: 누구한테 하는 말이 아니라 사람에게 가지 않고, 화면 채팅 칸엔 '혼잣말'로 보인다."""
        log = getattr(self, "said_log", None)
        if not isinstance(log, list):
            log = self.said_log = []
        n = (log[-1]["n"] + 1) if log else 1
        log.append({"n": n, "tick": self.lived, "text": str(text), "why": "혼잣말", "self": True})
        del log[:-30]

    def _private_outcome(self, g, found):
        """그 일이 끝났다: 혼잣말을 할지 말지, 혼잣말한 말투에 한 몸 동작이 통했나를 그 결과로 배운다. 해냈으면 그 말투의
        혼잣말로 해낸 수가 늘어 언젠가 속으로 들어간다."""
        ids = set(g.get("heard_ids") or []) | set(g.get("private_ids") or [])
        if ids:
            # 이 일을 하며 듣고 따라 한 말·나한테 한 말: 그 일이 됐나
            for rows in self._private_state()["heard"].values():
                for e in rows:
                    if e.get("id") in ids:
                        e["ok" if found else "fail"] = e.get("ok" if found else "fail", 0) + 1
        used = g.get("private") or []
        if not used:
            return
        f = self._language()[1]
        for frame, opt in used:
            f.update(frame, opt, bool(found), self.lived, count_try=False)   # 혼잣말(들은 말에 한 대답으로는 안 셈)
        if found:
            st = self._private_state()
            for frame in g.get("private_frames") or []:
                st["done"][frame] = st["done"].get(frame, 0) + 1

    def _speak_self(self, word, env=None):
        """스스로 말 걸기: 할 수 있는 말 중에서 겪은 결과로 고름. (친 말, 고른 반응). env: 말을 걸 세상 — 주면 그 사람과
        이미 둘이 아는 것은 다시 꺼내지 않고, 마음에 둔 것이 다 아는 것이면 화면에서 아직 안 나눈 것으로 눈길을 옮긴다(156)."""
        import language_learning as ll
        f = self._language()[1]
        who = getattr(getattr(env, "person", None), "kind", None) if env is not None else None
        given = self._shared_now(who) if env is not None else set()
        allowed = self._self_talk_options(word, given)
        if not allowed and given and env is not None:
            nxt = self._next_to_share(env, given)
            if nxt:
                env.focus = word = nxt                 # 그다음 새것으로 눈길이 감(가리키듯)
                allowed = self._self_talk_options(word, given)
        self._asked_frame = None
        if not allowed:
            return "…", None                          # 할 수 있는 말이 없다(소리만 — 진행기록 135)
        opt = f.choose(self.SELF_TALK, allowed=allowed)
        text, _ = self._say_content(opt, word)
        return text, opt

    def _self_talk_options(self, word, given=()):
        """스스로 말 걸 때 할 수 있는 것: 물음·그 낱말·읽은 것 — 이미 둘이 아는 것(given)은 빼고(156)."""
        import language_learning as ll
        fresh = not ({word, str(word).rsplit(".", 1)[0]} & set(given))
        allowed = []
        if self._question_frames_for(word) and fresh:
            allowed.append(ll.SAY_ASK)
        if self._sayable(word) and fresh:
            allowed.append(ll.SAY_ECHO)
        read = self._reproduce_one(((getattr(self, "read_pages", {}) or {}).get(word) or {}).get("text"), word, own=True)
        if read and self._informative(read, given):
            allowed.append(ll.SAY_READ)
        return allowed

    # 스스로 거는 말도 받아 준 것은 다시 꺼내지 않음(진행기록 156): 12개월 아기는 어른이 같이 보고 반겨 주면 다음 일에서 더 자주
    # 가리켰고, 어른이 아기만 보거나 그것만 보면(제대로 받아 주지 않으면) 같은 일에서 가리키기를 되풀이했다(Liszkowski·Carpenter·
    # Henning·Striano·Tomasello 2004, Dev Sci 7 — PubMed 초록만). 아이는 알맹이 있는 대답을 못 들었을 때 다시 물었다(Chouinard
    # 2007). 가장 새것을 말한 뒤에도 말을 이어 가면 그다음 새것을 말했다(Baker & Greenfield 1988 — 155). 그래서 내가 물음 칸에 친
    # 말에 그 사람이 알아듣고 알맹이 있게 대답하면 그 말의 낱말과 물은 것은 그 사람과 이미 둘이 아는 것이 된다(이야기가 이어지는
    # 동안 — 그 사람과 나눈 지 UTTERANCE_PATIENCE걸음이 지나면 다시 새것). 스스로 말을 걸 때 마음에 둔 것이 이미 둘이 아는 것이면
    # 화면에서 아직 안 나눈 것 중 가장 궁금한 것으로 눈길을 옮겨 그것을 말하고, 그런 게 없으면 소리만 낸다. 못 알아들었거나 알맹이
    # 없는 대답('몰라' 같은 것)이었으면 다시 물을 수 있다. 같은 사람과 주고받는 중에 받아 준 말(155)도 둘이 아는 것.
    # 153 씨앗 13: 물음 칸에 친 말 44개 중 24개가 대답을 들은 지 40걸음 안에 같은 말('내파일' 6번 등), 155: 31개 중 22개.
    def _note_shared(self, text, word, who):
        """그 사람이 내가 친 말을 알아듣고 알맹이 있게 대답함: 그 말의 낱말과 물은 것은 이제 그 사람과 둘이 아는 것(위)."""
        keep = self._shared_now(who)
        keep |= set(self._word_seq(text))
        if word:
            keep |= {word, str(word).rsplit(".", 1)[0]}
        self._talk_shared = {"source": who, "words": sorted(keep), "tick": self.lived}

    # 말 걸기는 나눌 새것이 있을 때(진행기록 158): 156으로 이미 둘이 아는 것을 다시 꺼내지 않게 하자, 그 사람과 다 나눴는데도
    # 말 걸기를 골라 소리만 냈다(156 씨앗 13, 375걸음: 물음 칸에 친 49번 중 32번이 '…'). 늘 대답해 주는 부모라 말 걸기는 '하면
    # 뭔가 바뀌는' 행동으로 남아 있었기 때문. 아기가 가리키는 건 무엇을 같이 보고 나누고 싶을 때이고, 어른이 같이 보고 반겨 주면 같은
    # 일에선 되풀이하지 않고 다음 일에서 가리켰다(Liszkowski 외 2004 — 156). 그래서 말할 수 있는 것(마음에 둔 것·화면에서 아직 안
    # 나눈 것)이 그 사람과 이미 다 나눈 것뿐이면 말 걸기는 고르지 않는다. 아직 말할 줄 아는 게 없을 때(소리로 부름)와 아직 나눈 게
    # 없을 때는 그대로. 나눈 지 오래되면(UTTERANCE_PATIENCE) 다시 새것.
    def _nothing_new_to_share(self, env):
        """그 사람과 이미 둘이 아는 것이 있고, 지금 말할 수 있는 것이 다 그것뿐인가(위)."""
        if env is None or getattr(env, "focus", None) is None:
            return False
        given = self._shared_now(getattr(getattr(env, "person", None), "kind", None))
        if not given:
            return False
        focus = env.focus
        if not ({focus, str(focus).rsplit(".", 1)[0]} & given) and not self._self_talk_options(focus):
            return False                         # 아직 안 나눈 것인데 이름을 모른다: 소리로라도 부를 수 있다
        if self._self_talk_options(focus, given):
            return False
        return self._next_to_share(env, given) is None

    def _shared_now(self, who=None):
        """그 사람과 지금 이야기에서 이미 둘이 아는 낱말: 물음 칸에 친 말에 받은 대답(위) + 주고받는 중에 받아 준 말(155)."""
        out = set()
        sh = getattr(self, "_talk_shared", None) or {}
        if sh and (who is None or sh.get("source") == who) and self.lived - sh.get("tick", -10 ** 9) <= self.UTTERANCE_PATIENCE:
            out |= set(sh.get("words") or ())
        pend = getattr(self, "pending_utterance", None) or {}
        if (pend.get("given") and (who is None or pend.get("source") == who)
                and self.lived - pend.get("tick", -10 ** 9) < self.UTTERANCE_PATIENCE):
            out |= set(pend["given"])
        return out

    def _next_to_share(self, env, given):
        """화면에서 아직 그 사람과 나누지 않은 것 중 말할 수 있고 가장 궁금한 것(없으면 None)."""
        import computer_world as cw
        scr = getattr(env, "screen", None)
        if scr is None:
            return None
        vocab = getattr(getattr(env, "source", None), "vocab", set()) or set()
        cands = []
        for t_ in scr.visible():
            name = scr.resolve(t_) or cw.strip_josa(t_, vocab) or t_
            stem = str(name).rsplit(".", 1)[0]
            if not name or name in cands or {name, stem} & set(given):
                continue
            if self._sayable(name) or self._sayable(stem):
                cands.append(name)
        if not cands:
            return None
        interest = self._computer_interest(env)
        return max(cands, key=lambda n: (interest(n), -cands.index(n)))

    def _watch_demo(self, env, demo):
        """사람이 직접 해 보였다: 주고받던 말투에 그 동작(몸:…)이 맞는 반응이라는 걸 보고 배운다(남이 하는 걸 보고 배움)."""
        pend = getattr(self, "pending_utterance", None) or {}
        resp = {v: k for k, v in self.BODY_ACTIONS.items()}.get(demo.get("as"))
        if pend.get("did") and resp:
            # 보고 배움 — 내가 해 본 대답이 아니라 '덜 해 본 것'으로는 안 셈(진행기록 145)
            self._language()[1].update(pend["did"][0][0], resp, True, self.lived, count_try=False)
        self._clog(f"👀 사람이 해 보임: {demo.get('as')} '{demo.get('word')}'")

    def _demo_done(self, env, ev, end=True):
        """사람이 해 보인 것이 끝났다: 그 말투엔 그걸 화면에 띄우는 것이었다(보고 배움). end: 주고받음도 끝."""
        import language_learning as ll
        pend = getattr(self, "pending_utterance", None) or {}
        m, f = self._language()
        m.observe(ev.get("text") or "")
        if pend.get("did"):
            first = pend["did"][0][0]
            f.update(first, ll.SEEK, True, self.lived, count_try=False)   # 보고 배움(내가 해 본 것 아님 — 진행기록 145)
            if self._shows_word(env, pend.get("word")):
                f.learn_target(first, env.screen.kind)
                src = env.screen.source or ""
                tail = ""
                if src.startswith(("file:", "run:")):
                    name = src.split(":", 1)[1].split("/")[-1]
                    tail = "." + name.rsplit(".", 1)[1] if "." in name else ""
                f.learn_form(first, tail)
        self._clog(f"👀 사람이 해 보임 끝: {str(ev.get('text') or '')[:30]}")
        if end:
            self._end_exchange(None, neutral=True)

    @staticmethod
    def _same_name(a, b):
        """같은 것의 이름인가: 똑같거나 끝(확장자)을 뗀 것이 같음('시계.exe'와 '시계')."""
        a, b = str(a or ""), str(b or "")
        return bool(a) and (a == b or a.rsplit(".", 1)[0] == b.rsplit(".", 1)[0])

    def _shows_word(self, env, word):
        """지금 화면에 그 낱말이 떠 있나(그 이름의 글·파일·실행 결과)."""
        if env is None or not word:
            return False
        t = str(getattr(env.screen, "title", "") or "")
        kind = getattr(env.screen, "kind", None)
        if kind in self.CONTENT_KINDS:
            return t == word or t.rsplit(".", 1)[0] == word
        return kind == "screen" and word in t

    def _says_again(self, segs, text, before):
        """방금 그 사람이 한 말을 다시 한 것인가: 똑같거나, 앞의 말(두 조각 이상)이 고스란히 다시 들어 있음 — 같은 말을 또 들은
        걸 알아챔(진행기록 139). 낱말 하나가 다시 나온 건 되풀이로 안 봄('응' → '응, 그게 사전')."""
        if not before:
            return False
        if str(text or "").strip() == str(before).strip():
            return True
        b = list(self._language()[0].segments(str(before)))
        n = len(b)
        seq = list(segs or [])
        return n >= 2 and any(seq[i:i + n] == b for i in range(len(seq) - n + 1))

    def _credit_uptake(self, pend):
        """그 사람이 내 차례를 곧바로 받아 하던 이야기를 이었다(③): 아직 결과를 못 받은 내 차례는 통한 것으로 배운다.
        '하던 대로'(가만히)는 받을 게 없어서 셈하지 않는다. 받아 준 차례는 주고받음이 끝날 때 다시 셈하지 않는다."""
        import language_learning as ll
        f = self._language()[1]
        did = pend.get("did") or []
        start = int(pend.get("credited", 0) or 0)
        spoke = False
        for fr_, opt in dict.fromkeys(tuple(d) for d in did[start:] if d and d[1]):
            if opt != ll.JUST:
                f.update(fr_, opt, True, self.lived)
            spoke = spoke or str(opt).startswith("말:")
        if spoke and pend.get("said"):
            # 내가 한 말을 받아 주었다: 이 주고받음에선 그 말의 낱말은 이미 둘이 아는 것(155 — 아래 _informative). 물었으면 물은
            # 그것도(175 — 물음 틀에 넣은 낱말은 끝부분과 붙어 한 조각으로 들릴 수 있음: '머리야?')
            asked = pend.get("asked")
            more = {asked, str(asked).rsplit(".", 1)[0]} if asked else set()
            pend["given"] = sorted(set(pend.get("given") or ()) | set(self._word_seq(pend["said"])) | more)
        pend["credited"] = len(did)
        pend["uptakes"] = int(pend.get("uptakes", 0) or 0) + 1
        c = self._growth()["counts"]
        c["taken_up"] = c.get("taken_up", 0) + 1     # 받아 준 차례 수(재는 데 씀 — ⑧ 차례 수)

    def _miss_uptake(self, pend):
        """그 사람이 다시 말했는데 내 차례를 받아 준 게 아니다(하던 이야기를 바로 이어 가지 않음·같은 말을 되풀이함·다른
        이야기): 아직 결과를 못 받은 내 차례는 그 자리에서 안 통한 것으로 배운다. 아기는 제 소리 바로 뒤에 엄마가
        반응했는지를 보고 그 자리에서 소리를 바꿨다 — 바로 뒤가 아닌 반응은 그러지 못했다(Goldstein·King·West 2003, 8개월;
        Goldstein·Schwade 2008, 9.5개월). 전엔 주고받음이 끝나야 한꺼번에 배워서, 40걸음 안에 또 말을 거는 LLM 부모와는
        주고받음 하나가 400걸음 이어지는 동안 같은 몸 동작을 17번 되풀이했다(진행기록 146). '하던 대로'는 맞았는지 모름으로
        둔다(주고받음이 끝날 때처럼). 받아 준 차례·안 받아 준 차례 모두 주고받음이 끝날 때 다시 셈하지 않는다('credited'까지)."""
        import language_learning as ll
        f = self._language()[1]
        did = pend.get("did") or []
        start = int(pend.get("credited", 0) or 0)
        for fr_, opt in dict.fromkeys(tuple(d) for d in did[start:] if d and d[1]):
            if opt != ll.JUST:
                f.update(fr_, opt, False, self.lived)
        pend["credited"] = len(did)

    def _end_exchange(self, good, neutral=False):
        """주고받음이 끝났다: 그 사이 들은 말투마다 한 반응에 결과를 나눠 준다. good: 좋다(True)·아니다(False)·반응 없음(None).
        neutral: 해 보임이 끝난 것처럼 좋다·아니다가 아닌 끝 — 셈하지 않음. 곧바로 받아 준 차례(③ _credit_uptake)는 이미 셈해서
        다시 안 셈한다."""
        import language_learning as ll
        pend = getattr(self, "pending_utterance", None) or {}
        self.pending_utterance = {}
        if not pend:
            return
        m, f = self._language()
        # 같은 말투에 같은 반응을 여러 번 했어도(같은 귀띔을 거듭 들음) 한 번 주고받은 것은 한 번으로 셈
        did = [list(k) for k in dict.fromkeys(tuple(d) for d in pend.get("did") or [] if d and d[1])]
        rest = [list(k) for k in dict.fromkeys(tuple(d) for d in (pend.get("did") or [])[int(pend.get("credited", 0) or 0):]
                                                if d and d[1])]
        env = getattr(self, "_env", None)
        if not neutral:
            for fr_, opt in rest:
                if good is None and opt == ll.JUST:
                    continue                             # 하던 대로 했는데 반응이 없었다: 맞았는지 모름
                f.update(fr_, opt, bool(good), self.lived)
            if good is not None and did and self._shows_word(env, pend.get("word")):
                first = did[0][0]
                # 좋다·아니다 할 때 그 낱말이 화면에 떠 있었다: 그 말투에 화면을 띄운 것이 통했나/아니었나도 겪음(알아챔)
                if all(o != ll.SEEK for _f, o in did):
                    f.update(first, ll.SEEK, bool(good), self.lived, count_try=False)   # 알아챔(해 본 것 아님 — 145)
                if good:
                    f.learn_target(first, env.screen.kind)
                    src = env.screen.source or ""
                    tail = ""
                    if src.startswith(("file:", "run:")):
                        name = src.split(":", 1)[1].split("/")[-1]
                        tail = "." + name.rsplit(".", 1)[1] if "." in name else ""
                    f.learn_form(first, tail)
                elif env.screen.kind in self.CONTENT_KINDS:
                    f.learn_not_target(first, env.screen.kind)
            if good is not None and pend.get("heard_how"):
                f.learn_heard_how(pend["heard_how"], bool(good))
            if good and any(o.startswith("말:") and o != ll.SAY_DUNNO for _f, o in did):
                c = self._growth()["counts"]
                c["answer_right"] = c.get("answer_right", 0) + 1
        g = self.current_goal or {}
        if g.get("word") == pend.get("word") and g.get("from") == pend.get("source") and good is not None:
            self._finish_goal(bool(good), "사람 반응")

    # ───────────── 자라는 단계(할 수 있게 된 것으로) ─────────────
    def _growth(self):
        st = getattr(self, "milestone_state", None)
        if not isinstance(st, dict) or "reached" not in st:
            st = self.milestone_state = {"reached": {}, "counts": {}, "log": []}
            c = st["counts"]           # 전에 살던 기록이 있으면 셈을 이어받는다
            for g in getattr(self, "goal_history", None) or []:
                if g.get("found") and g.get("from") in self.PERSON_SOURCES:
                    c["person_found"] = c.get("person_found", 0) + 1
                elif g.get("found") and g.get("from") in ("self", "hypothesis"):
                    c["self_found"] = c.get("self_found", 0) + 1
        return st

    def _known_word_count(self):
        """아는 낱말: 직접 읽은 것 + 사람에게 뜻을 들은 것(알맹이 없는 대답 빼고 — 진행기록 137)."""
        known = set(getattr(self, "read_pages", {}) or {})
        idx = self._reply_words()
        for w, v in (getattr(self, "heard_answers", {}) or {}).items():
            if any(not self._empty_reply(a.get("text"), idx) for a in v):
                known.add(w)
        return len(known)

    def _understood_frames(self):
        """알아듣는 말투: '그냥' 말고 어떤 반응이든 세 번 넘게 해서 대부분 좋아한 말투(겪은 것만)."""
        try:
            f = self._language()[1]
        except Exception:
            return 0
        n = 0
        for frame, v in list(f.values.items()):
            if not isinstance(frame, str) or "_" not in frame.split():
                continue
            for o in v:
                if o == "그냥":
                    continue
                good, bad = v[o][0] - 1.0, v[o][1] - 1.0
                if good >= 3 and good >= 0.6 * (good + bad):
                    n += 1
                    break
        return n

    def _growth_measures(self):
        c = self._growth()["counts"]
        think = 0
        try:
            if self._concepts().groups:
                think = sum(1 for h in self._hypotheses().items.values()
                            if h.get("status") in ("맞았음", "맞는 것 같음", "모두는 아님(대부분 그럼)"))
        except Exception:
            think = 0
        return {"react": c.get("person_found", 0) + c.get("answer_right", 0), "frames": self._understood_frames(),
                "words": self._known_word_count(), "answers": c.get("answer_right", 0),
                "alone": c.get("alone_found", 0), "self": c.get("self_found", 0), "think": think}

    def _growth_stage(self):
        """지금 단계: 이정표를 앞에서부터 차례로 넘은 만큼(건너뛰지 않음). 처음 넘은 이정표는 걸음과 함께 적는다."""
        st = self._growth()
        m = self._growth_measures()
        for name, _stage, key, need in GROWTH_STAGES:
            if name not in st["reached"] and m[key] >= need:
                st["reached"][name] = self.lived
                st["log"] = (st["log"] + [{"tick": self.lived, "이정표": name}])[-50:]
                self._clog(f"🌱 이정표: {name} ({self.lived}걸음)")
        k = 0
        for name, _stage, _key, _need in GROWTH_STAGES:
            if name not in st["reached"]:
                break
            k += 1
        name = GROWTH_STAGES[k - 1][1] if k else GROWTH_START
        out = {"id": k, "name": name, "built": True}
        if k < len(GROWTH_STAGES):
            nxt, _s, key, need = GROWTH_STAGES[k]
            out["next"] = f"{nxt} {min(m[key], need)}/{need}"
        if st.get("stage") != k:
            st["stage"] = k
        return out

    def _growth_view(self):
        st = self._growth()
        now = self._growth_stage()
        return {"단계": f"{now['id']}. {now['name']}", "다음 이정표": now.get("next"),
                "이정표(처음 해낸 걸음)": dict(st["reached"])}


    def _friend_heard(self, ev, env, tick):
        """친구가 한 일: 오고 감, 물음(친구와 주고받는 것은 엄마와 주고받던 것과 따로 기억), 알게 됨·몰라서 그만둠."""
        what = ev.get("what")
        if what == "came":
            self._clog("👋 친구가 왔다")
        elif what == "left":
            self._clog("👋 친구가 갔다")
        elif ev.get("type") == "utter":
            mom_pend = getattr(self, "pending_utterance", None) or {}
            self.pending_utterance = {}
            self._hear_utterance(ev.get("text") or "", "친구", env)
            fp = getattr(self, "pending_utterance", None) or {}
            self._friend_pend = dict(fp) if fp.get("source") == "친구" else None
            self.pending_utterance = mom_pend
        elif what in ("learned", "dunno", "gaveup"):
            import language_learning as ll
            fp = getattr(self, "_friend_pend", None) or {}
            self._friend_pend = None
            if fp.get("did") and what != "gaveup":
                for fr_, rs_ in fp["did"]:
                    if rs_ and rs_ != ll.JUST:
                        self._language()[1].update(fr_, rs_, True, self.lived)   # 친구가 바라던 대로 반응이 됨
            self._clog(f"👂 친구: {ev.get('text')}")

    # ───────────── 말하기가 자라기(써 보며 늘기) ─────────────


    # ───────────── 아는 느낌(내가 아는지 모르는지 알기) ─────────────
                                        # 모르면 처음부터 '몰라'라서 대답에선 안 생김. 옛 기억에 남은 셈 때문에 둠

    def _knows(self):
        st = getattr(self, "know_state", None)
        if not isinstance(st, dict) or "bins" not in st:
            # 처음엔 다 안다고 여김(어린아이는 자신만만하다) — 대답이 맞았나 틀렸나를 겪으며 가려진다
            st = self.know_state = {"bins": {}, "answered": 0, "unsure": 0, "dunno": 0, "log": []}
        st["bins"].pop("읽음·흐림", None)                 # 예전 기억에 남은 칸(2026-12-08부터 기억은 흐려지지 않음)
        st.pop("gist_said", None)
        return st

    def _note_gap(self, word, source):
        """물었는데 몰랐다: 모르는 걸 안 것 — 나중에 할 일이 없을 때 스스로 찾아 읽어 알아낸다. 누가 물어서 모르는 걸
        알게 되면 그게 더 궁금해진다(모르는 틈이 눈에 띄면 궁금해짐 — Loewenstein 1994)."""
        if not word or word in (getattr(self, "read_pages", {}) or {}):
            return
        st = self._knows()
        gaps = st.setdefault("gaps", {})
        gaps[word] = {"tick": self.lived, "who": source}
        st["gap_seen"] = st.get("gap_seen", 0) + 1

    def _close_gap(self, word):
        """몰랐던 걸 읽었다: 이제 안다(다음에 물으면 읽은 것으로 대답)."""
        st = self._knows()
        rec = (st.get("gaps") or {}).pop(word, None)
        if rec is None:
            return
        st["gap_learned"] = st.get("gap_learned", 0) + 1
        st["gap_log"] = (st.get("gap_log", []) + [{"말": word, "몰랐던 때": rec.get("tick"), "알게 된 때": self.lived,
                                                     "물은 사람": rec.get("who")}])[-20:]
        self._clog(f"💡 몰랐던 '{word}' — 읽어서 알게 됨({self.lived - rec.get('tick', self.lived)}걸음 뒤)")


    def _know_view(self):
        st = self._knows()
        return {"물었을 때 몰랐던 것": st.get("gap_seen", 0),
                "몰랐다가 스스로 읽어서 알게 됨": st.get("gap_learned", 0),
                "아직 못 알아낸 것": len(st.get("gaps") or {})}

    def _say(self, env, text, to=None, who=None, why=None):
        """사람에게 말한다(한 걸음에 한 마디 — 같은 걸음에 또 말하면 앞의 말은 사람이 못 듣는다). to: 친구에게.
        who: 누구에게 하는 말인가 — 채팅하는 사람(human)에게 스스로 한 말(들은 말에 말로 반응한 것)은
        화면 채팅 칸에 보이게 적어 둔다(채팅에 바로 한 대답은 채팅 칸에 이미 보이니 빼고)."""
        if hasattr(env, "agent_say"):
            if to == "친구":
                env.agent_say(text, to)
            else:
                env.agent_say(text)
        self._spoke_tick = self.lived
        import language_learning as ll
        self._note_said(text, own=why != ll.SAY_ECHO)   # 말해 본 조각(진행기록 148), 바로 따라 한 말은 내 말 길이로 안 침(153)
        if who == "human" and not getattr(self, "_in_chat", False):
            log = getattr(self, "said_log", None)
            if not isinstance(log, list):
                log = self.said_log = []
            n = (log[-1]["n"] + 1) if log else 1
            log.append({"n": n, "tick": self.lived, "text": str(text), "why": why})
            del log[:-30]

    # ───────────── 몸에 밴 동작(덩어리) ─────────────
    CHUNK_AFTER = 5          # 같은 행동 순서로 이만큼 해내면 몸에 배어 한 덩어리가 된다
    CHUNK_LENS = (2, 3)      # 덩어리 길이(목표를 해내기 바로 전 몇 동작)

    def _chunks(self):
        st = getattr(self, "chunk_state", None)
        if not isinstance(st, dict) or "seqs" not in st:
            st = self.chunk_state = {"seqs": {}, "chunks": {}, "log": [], "runs": 0}
        return st

    def _kinds_for(self, g):
        """그 목표를 이룬 것으로 칠 화면 종류(그 말투로 좋아했던 화면, 모르면 내용이 보이는 화면)."""
        if g.get("frame"):
            kind = self._language()[1].target_kind(g["frame"])
            if kind:
                return kind
        return "page,file,output"

    def _chunk_start(self, g, action, avoid=()):
        """목표를 하다가, 몸에 밴 덩어리가 시작되던 바로 그 상황(같은 화면·같은 목표 종류)에서 그 첫 동작을 하면
        그 덩어리를 이어서 한다(생각 없이)."""
        pick, self._chunk_pick = getattr(self, "_chunk_pick", None), None   # 계획에서 한 걸음으로 고른 덩어리
        if getattr(self, "_chunk_run", None):
            return
        st = self._chunks()
        env = getattr(self, "_env", None)
        here = getattr(getattr(env, "screen", None), "kind", None)
        gk = self._kinds_for(g)
        best = None
        for key, ch in st["chunks"].items():
            acts = ch["acts"]
            if acts[0] != action or ch["start"] != here or ch["goal"] != gk or any(a in avoid for a in acts):
                continue
            ok, n = ch["runs"]
            if n >= 4 and ok < 0.5 * n:
                continue                                  # 덩어리로 해서 자꾸 안 됐다: 지금은 안 씀
            score = (ok + 1) / (n + 2) + 0.01 * len(acts) + (10.0 if key == pick else 0.0)
            if best is None or score > best[0]:
                best = (score, key)
        if best:
            ch = st["chunks"][best[1]]
            if best[1] == pick:
                st["planned"] = st.get("planned", 0) + 1
            self._chunk_run = {"key": best[1], "acts": ch["acts"], "after": ch["after"], "i": 1,
                               "goal": g.get("word"), "tick": self.lived}

    def _chunk_next(self, env, g):
        """덩어리를 하는 중이면 다음 동작. 앞 동작 뒤에 늘 되던 화면이 아니거나, 누를 차례인데 찾는 게 안 보이면 멈춘다."""
        run = getattr(self, "_chunk_run", None)
        if not run:
            return None
        if run["goal"] != g.get("word"):
            self._chunk_run = None
            return None
        i = run["i"]
        if i >= len(run["acts"]):
            self._chunk_finish(False, "덩어리를 다 했는데 아직 못 이룸")   # 이 상황엔 안 맞았다
            return None
        if env.screen.kind != run["after"][i - 1]:
            self._chunk_finish(False, "늘 되던 화면이 아니라 멈춤")
            return None
        act = run["acts"][i]
        if act in ("follow", "run") and not self._sees_what_it_seeks(env):
            # 한 번이든 두 번이든 누를 것(찾던 것)이 보여야 한다(전엔 '실행'이 연 파일 화면에서 하는 것이었는데, 집이 윈도우처럼
            # 바뀌어 두 번 누르기가 됨 — 2026-12-09)
            self._chunk_finish(False, "누를 것이 안 보여 멈춤")
            return None
        if act == "search":
            env.focus = g["word"]
        run["i"] = i + 1
        return act

    def _chunk_finish(self, ok, why, count=True):
        run = getattr(self, "_chunk_run", None)
        self._chunk_run = None
        if not run:
            return
        st = self._chunks()
        ch = st["chunks"].get(run["key"])
        if ch is None:
            return
        if count:
            ch["runs"][0] += bool(ok)
            ch["runs"][1] += 1
            st["runs"] = st.get("runs", 0) + 1
        if not ok:
            self._clog(f"🧩 몸에 밴 '{self._chunk_ko(ch['acts'])}' — {why}")

    def _chunk_end(self, g, found):
        """목표가 끝났다: 하던 덩어리가 이 목표로 끝났는지 적고, 해냈으면 바로 전 동작 순서(화면이 바뀐 것만)를
        같은 상황끼리 셈해서 여러 번 해낸 순서는 몸에 밴 덩어리로 만든다."""
        run = getattr(self, "_chunk_run", None)
        if run and run.get("goal") == g.get("word"):
            if found:
                self._chunk_finish(run["i"] >= len(run["acts"]), "다 하기 전에 이룸")
            else:
                self._chunk_finish(False, "하던 일이 끝남(새 말 등)", count=False)   # 덩어리 탓인지 몰라서 안 셈
        if not found:
            return
        st = self._chunks()
        acts = [a for a in (g.get("acts") or []) if isinstance(a, list) and len(a) == 4]
        gk = self._kinds_for(g)
        for k in self.CHUNK_LENS:
            if len(acts) < k:
                continue
            tail = acts[-k:]
            names = [a[0] for a in tail]
            if "wait" in names or len(set(names)) == 1 or not all(a[3] for a in tail):
                continue                                  # 기다리기·같은 동작만·화면이 안 바뀐 동작이 끼면 안 셈
            key = f"{tail[0][1]}|{gk}|" + ">".join(names)
            st["seqs"][key] = st["seqs"].get(key, 0) + 1
            if st["seqs"][key] >= self.CHUNK_AFTER and key not in st["chunks"]:
                st["chunks"][key] = {"acts": names, "after": [a[2] for a in tail], "start": tail[0][1], "goal": gk,
                                     "made": self.lived, "runs": [0, 0]}
                st["log"] = (st["log"] + [{"tick": self.lived, "덩어리": self._chunk_ko(names), "시작 화면": tail[0][1]}])[-20:]
                self._clog(f"🧩 몸에 뱀: '{self._chunk_ko(names)}' ({tail[0][1]} 화면에서, {st['seqs'][key]}번 해냄)")

    _ACT_KO = {"search": "찾기", "follow": "누르기", "back": "뒤로", "home": "처음 화면", "read": "읽기",
               "run": "두 번 누르기", "ask": "묻기", "wait": "기다리기", "type": "글자 치기"}   # 두 번 누르기 = 열기·켜기(집이 윈도우처럼, 2026-12-09)

    def _chunk_ko(self, acts):
        return " → ".join(self._ACT_KO.get(a, a) for a in acts)

    def _chunk_view(self):
        st = self._chunks()
        return {"덩어리": {f"{v['start']} 화면에서 {self._chunk_ko(v['acts'])}": {"만든 걸음": v["made"], "써서 [해냄, 씀]": v["runs"]}
                         for v in st["chunks"].values()},
                "덩어리로 한 횟수": st.get("runs", 0),
                "계획에서 한 걸음으로 고른 횟수": st.get("planned", 0),
                "자주 해낸 순서": dict(sorted(((f"{k.split('|')[0]} 화면에서 {self._chunk_ko(k.split('|')[-1].split('>'))}", n)
                                          for k, n in st["seqs"].items()), key=lambda kv: -kv[1])[:6])}

    # ───────────── 생각 그릇(몇 걸음 앞까지 내다보나) ─────────────
    PLAN_START_DEPTH = 2     # 처음엔 두 걸음 앞까지
    PLAN_GROW_AFTER = 10     # 지금 깊이 끝까지 내다본 계획을 이만큼 지켜보고
    PLAN_GROW_OK = 0.6       # 이만큼 넘게 내다본 대로 되면 한 걸음 더 내다본다(끝없이 — 정해 둔 끝 없음)

    def _plans(self):
        st = getattr(self, "plan_state", None)
        if not isinstance(st, dict) or "depth" not in st:
            st = self.plan_state = {"depth": self.PLAN_START_DEPTH, "uses": {}, "log": []}
        return st

    def _plan_reach(self):
        """지금 내다보는 깊이와 한꺼번에 마음에 두는 갈래 수(깊이와 함께 자람)."""
        d = max(1, int(self._plans()["depth"]))
        return d, min(32, 6 + d)

    @staticmethod
    def _plan_key(signal):
        """계획이 맞았나 볼 때 보는 것: 어떤 화면이 됐나, 찾던 것이 맞나(사람 말소리 같은 건 내다볼 수 없으니 뺌)."""
        return {t for t in (signal or ()) if isinstance(t, str) and t.startswith(("scr:", "match:"))}

    def _plan_check(self, action):
        """지켜보던 계획: 그 계획대로 했으면 내다본 화면이 됐나(떠올린 갈래 안에 있었나). 끝까지 맞으면 '내다본 대로',
        어긋나면 '아님'.
        계획과 다르게 움직였으면 셈하지 않는다. 지금 깊이 끝까지 내다본 계획이 대부분 맞으면 한 걸음 더 내다보게 자란다."""
        watch = getattr(self, "_plan_watch", None)
        if not watch:
            return
        steps, i = watch["steps"], watch["i"]
        step = steps[i]
        if action != step.get("action"):
            self._plan_watch = None                       # 계획대로 안 했다(셈 안 함)
            return
        if not self._plan_key(self.last_signal) <= self._plan_key(step.get("after")):   # 떠올린 것 안에 있었나
            self._plan_note(len(steps), False)
            self._plan_watch = None
            return
        watch["i"] = i + 1
        if watch["i"] >= len(steps):
            self._plan_note(len(steps), True)
            self._plan_watch = None

    def _plan_note(self, length, ok):
        st = self._plans()
        row = st["uses"].setdefault(str(length), [0, 0])
        row[0] += bool(ok)
        row[1] += 1
        d = int(st["depth"])
        if length != d:
            return
        since = st.setdefault("since", {}).get(str(d), [0, 0])
        n, good = row[1] - since[1], row[0] - since[0]
        if n >= self.PLAN_GROW_AFTER and good >= self.PLAN_GROW_OK * n:
            st["depth"] = d + 1
            st["since"][str(d + 1)] = list(st["uses"].get(str(d + 1), [0, 0]))
            rec = {"tick": self.lived, "깊이": d + 1, "까닭": f"{d}걸음 계획이 내다본 대로 {good}/{n}"}
            st["log"] = (st["log"] + [rec])[-20:]
            self._clog(f"🧠 생각 그릇이 자람: 이제 {d + 1}걸음 앞까지 내다봄({rec['까닭']})")

    def _plan_view(self):
        st = self._plans()
        d, w = self._plan_reach()
        return {"내다보는 걸음": d, "한꺼번에 두는 갈래": w,
                "걸음 수마다 계획이 내다본 대로 됐나 [맞음, 지켜봄]": dict(sorted(st["uses"].items(), key=lambda kv: int(kv[0]))),
                "자란 때": list(st["log"][-6:])}

    # ───────────── 머릿속 지도(어디서 무엇을 봤나) ─────────────
    MAP_KINDS = ("home", "folder", "dict", "web", "page", "file", "results", "output")
    MAP_MAX_NODES = 400

    def _maps(self):
        st = getattr(self, "map_state", None)
        if not isinstance(st, dict) or "seen" not in st:
            st = self.map_state = {"seen": {}, "edges": {}, "visits": {}, "visit_id": 0, "routes": 0, "log": []}
        return st

    @staticmethod
    def _node_of(screen):
        """화면 하나(머릿속 지도의 한 곳): 종류와 제목."""
        return f"{getattr(screen, 'kind', '?')}:{getattr(screen, 'title', None) or ''}"

    def _map_note(self, env, action):
        """한 걸음마다 지도에 적는다: 이 화면에서 본 이름들(몇 번 와서 몇 번 봤나), 누르면 어디로 갔나."""
        scr = env.screen
        if scr.kind not in self.MAP_KINDS:
            return
        mp = self._maps()
        node = self._node_of(scr)
        vis = getattr(self, "_map_visit", None)
        if env.last_effect == "new" or not vis or vis[0] != node:
            mp["visit_id"] = mp.get("visit_id", 0) + 1
            mp["visits"][node] = mp["visits"].get(node, 0) + 1
            self._map_visit = vis = (node, mp["visit_id"])
            before = getattr(self, "_node_before", None)
            if action in ("follow", "run") and before and before != node:
                title = scr.title or ""
                pressed = getattr(self, "_pressed_before", None)
                if pressed and (pressed == title or pressed.split(".")[0] == title):
                    label = pressed                    # 내가 누른 그것(이름이 겹쳐도 헷갈리지 않음)
                else:
                    label = next((n for n in (getattr(self, "_names_before", None) or [])
                                  if n == title or n.split(".")[0] == title), None)
                if label:
                    mp["edges"].setdefault(before, {})[label] = node     # 거기서 이걸 누르면 여기로 온다
                    mp.setdefault("how", {}).setdefault(before, {})[label] = action   # 한 번 눌러서인지 두 번 눌러서인지
        row = mp["seen"].setdefault(node, {})
        for t in scr.visible():
            n = scr.resolve(t)
            if n:
                r = row.setdefault(n, [0, -1])
                if r[1] != vis[1]:                  # 한 번 와서 본 것은 한 번으로 센다
                    r[0] += 1
                    r[1] = vis[1]
        if len(mp["visits"]) > self.MAP_MAX_NODES:
            for k, _v in sorted(mp["visits"].items(), key=lambda kv: kv[1])[:len(mp["visits"]) - self.MAP_MAX_NODES]:
                mp["visits"].pop(k, None)
                mp["seen"].pop(k, None)
                mp["edges"].pop(k, None)
                mp.get("how", {}).pop(k, None)

    def _map_route(self, env, target):
        """그걸 본 적 있는 곳까지 머릿속 지도에서 가장 쉬운 길을 찾아 첫걸음을 고른다
        (매번 거기 있던 것일수록 믿음). 처음 화면은 언제든 갈 수 있다. 모르면 None."""
        import heapq
        mp = self._maps()
        here = self._node_of(env.screen)
        is_target = lambda n: n == target or n.split(".")[0] == target

        def chance(node, name):
            v = max(1, mp["visits"].get(node, 1))
            r = mp["seen"].get(node, {}).get(name)
            return min(1.0, r[0] / v) if r else 0.0

        # 지금 화면: 끝까지 다 봤으면 이번에 본 것만 있다(아래에 더 있을 수도 없다)
        at_end = env.screen.cursor + len(env.screen.visible()) >= len(env.screen.words)
        visit = (getattr(self, "_map_visit", None) or (None, None))
        def here_now(name):
            r = mp["seen"].get(here, {}).get(name)
            return not at_end or bool(r and visit[0] == here and r[1] == visit[1])

        # 이번 일에서 끝까지 봤는데 없던 곳은 다시 가 보지 않는다(전에 거기서 봤더라도) — 전에는 처음 화면에서 본 적 있는
        # 말을 찾으러 처음 화면을 끝까지 보고, 없으면 딴 데 갔다가 또 처음 화면으로 돌아오기를 되풀이했다
        g = getattr(self, "current_goal", None) or {}
        looked = g.setdefault("looked", []) if g.get("word") == target else []
        if at_end and here not in looked and not any(is_target(n) and here_now(n) for n in mp["seen"].get(here, {})):
            looked.append(here)
        dist, first, heap, best = {here: 0.0}, {here: None}, [(0.0, here)], None
        while heap:
            d, node = heapq.heappop(heap)
            if d > dist.get(node, 1e9) or (best and d >= best[0]):
                continue
            for name in mp["seen"].get(node, {}):
                # 지금 그걸 열어 놓은 화면이면 거기 보이는 제목 낱말은 누를 데가 아니다. 목록 화면(바탕화면·폴더·결과·시작
                # 페이지)은 제목이 찾는 말과 같아도('동물' 폴더 안의 '동물.txt') 안의 것을 누를 수 있다
                listing = env.screen.kind in ("home", "folder", "results", "dict", "web")
                if node == here and ((not listing and env.screen.title in (target, name)) or not here_now(name)):
                    continue
                # 이번에 봤는데 없던 곳 · 눌러 보니 찾는 종류가 아니던 곳은 빼고
                if is_target(name) and node not in looked and not self._leads_elsewhere(node, name):
                    total = d + 1.0 / max(chance(node, name), 0.05)
                    if best is None or total < best[0]:
                        best = (total, node, name)
            for name, nxt in mp["edges"].get(node, {}).items():
                p = chance(node, name)
                if p <= 0 or (node == here and not here_now(name)):
                    continue
                nd = d + 1.0 / max(p, 0.05)
                if nd < dist.get(nxt, 1e9):
                    # 그때 어떻게 눌러서(한 번·두 번) 갔는지도 떠올린다(모르면 None — 그때 겪은 대로 고름)
                    dist[nxt], first[nxt] = nd, first[node] or ("press", name, mp.get("how", {}).get(node, {}).get(name))
                    heapq.heappush(heap, (nd, nxt))
            if node != "home:" and d + 1.0 < dist.get("home:", 1e9):
                dist["home:"], first["home:"] = d + 1.0, first[node] or ("home", None)
                heapq.heappush(heap, (d + 1.0, "home:"))
        if best is None:
            return None
        step = first[best[1]] or ("press", best[2], mp.get("how", {}).get(best[1], {}).get(best[2]))
        if step[0] == "home":
            act = "home"
        else:
            names = [env.screen.resolve(t) for t in env.screen.visible()]
            if step[1] in names:
                env.focus = step[1]
                act = step[2] if len(step) > 2 and step[2] in ("follow", "run") else self._reach_action(env)
            elif not at_end:
                act = "read"                       # 이 화면 아래쪽에 있었다: 더 내려 본다
            else:
                return None
        mp["routes"] = mp.get("routes", 0) + 1
        mp["log"] = (mp["log"] + [{"tick": self.lived, "찾는 것": target, "본 곳": best[1], "첫걸음": act}])[-30:]
        return act

    def _map_view(self):
        mp = self._maps()
        return {"기억하는 곳": len(mp["visits"]), "아는 길(누르면 가는 곳)": sum(len(v) for v in mp["edges"].values()),
                "지도로 길 찾은 횟수": mp.get("routes", 0), "최근": list(mp["log"][-6:])}

    # ───────────── 사람과 함께 배우기 ─────────────
    SOCIAL_WINDOW = 10       # 사람이 말하거나 컴퓨터를 만진 뒤 이만큼은 '사람과 함께'
    JOINT_WINDOW = 40        # 사람이 말하거나 누른 것은 이만큼 안에 보면 '같이 본 것'
    SOCIAL_GAIN = 0.2        # 사람과 함께일 때 익힌 것은 이만큼 더 세게
    JOINT_GAIN = 0.3         # 사람이 말하거나 누른 바로 그것을 보면 이만큼 더(같이 보기)

    def _social(self):
        st = getattr(self, "social_state", None)
        if not isinstance(st, dict) or "said" not in st:
            st = self.social_state = {"last": None, "said": {}, "with": 0, "joint": 0, "alone": 0, "log": []}
        return st

    def _person_here(self, tick, words=()):
        """사람이 곁에 있다: 말했거나(시뮬·채팅) 대답했거나 컴퓨터를 만졌다(진짜 PC).
        사람이 말하거나 누른 것은 같이 보는 것으로 적어 둔다."""
        st = self._social()
        st["last"] = tick
        said = st["said"]
        for w in words or ():
            if isinstance(w, str) and w:
                said[w] = tick
        if len(said) > 80:
            for w, _t in sorted(said.items(), key=lambda kv: kv[1])[:len(said) - 80]:
                said.pop(w, None)

    def _with_person(self, tick):
        """지금 사람과 함께인가: 방금 사람이 말했거나 만졌거나, 사람이 부탁한 걸 하며 반응을 기다리는 중(사람도 기다림)."""
        st = self._social()
        if st.get("last") is not None and tick - st["last"] <= self.SOCIAL_WINDOW:
            return True
        g = getattr(self, "current_goal", None) or {}
        pend = getattr(self, "pending_utterance", None) or {}
        return bool(g.get("from") in self.PERSON_SOURCES and g.get("frame") and pend.get("frame") == g.get("frame"))

    def _social_boost(self, title, tick):
        """사람과 함께 익히면 더 세게, 사람이 말하거나 누른 그것이면 더(Kuhl 2003: 사람과 함께일 때 배움 / 같이 보기).
        혼자 읽을 때는 그대로(1)."""
        st = self._social()
        if not self._with_person(tick):
            st["alone"] = st.get("alone", 0) + 1
            return 1.0
        boost, why = 1.0 + self.SOCIAL_GAIN, "사람과 함께"
        t = st["said"].get(title)
        if t is not None and tick - t <= self.JOINT_WINDOW:
            boost += self.JOINT_GAIN
            why = "사람이 말한 그것을 같이 봄"
            st["joint"] = st.get("joint", 0) + 1
        else:
            st["with"] = st.get("with", 0) + 1
        st["log"] = (st["log"] + [{"tick": tick, "익힌 것": title, "왜": why, "더 세게": round(boost, 2)}])[-30:]
        self._clog(f"🤝 {why}: '{title}' 더 세게 기억(×{boost:.1f})")
        return boost

    def _social_view(self):
        st = self._social()
        return {"혼자 익힘": st.get("alone", 0), "사람과 함께 익힘": st.get("with", 0),
                "사람이 말한 그것을 같이 보며 익힘": st.get("joint", 0), "최근": list(st["log"][-6:])}

    def _note_heard(self, word, text, source, frame):
        """사람(·친구)에게 들은 말을 그 낱말에 대해 들은 것으로 남긴다(어떤 말투로 들었는지도) — 나중에 말할 거리."""
        if not word or not (source in self.PERSON_SOURCES or source == "친구"):
            return
        rec = {"text": text, "tick": self.lived, "from": source, "how": "들음", "frame": frame}
        page = (getattr(self, "read_pages", {}) or {}).get(word)
        if page:
            rec["matches_reading"] = (text == page.get("text"))
        self.heard_answers.setdefault(word, []).append(rec)
        del self.heard_answers[word][:-20]

    # ───────────── 여러 번 들으며 짝 맞추기(진행기록 143) ─────────────
    # 가리킨 것도, 같이 보는 것도, 아는 것도 없이 들은 낱말은 찾으러 가지 않고 그때 화면에 같이 있던 것들을 모아 둔다. 그
    # 낱말을 들을 때마다 늘 같이 있던 것이 하나로 좁혀지면 그 낱말은 그것을 가리킨다고 본다 — 12·14개월 아기는 한 장면으로는
    # 모르는 짝을 여러 장면에 걸쳐 알아냈다(Smith & Yu 2008). 한 번 들은 장면만으로는 우연인지 모르니 두 장면부터 맞춰 본다.
    # 이름은 끝(확장자)을 뗀 것으로 모은다('사전.exe'와 '사전'은 하나).

    @staticmethod
    def _scene_of(stems):
        return sorted({str(n).rsplit(".", 1)[0] if "." in str(n) else str(n) for n in stems if n})

    def _xsit(self):
        st = getattr(self, "cross_sit_state", None)
        if not isinstance(st, dict):
            st = self.cross_sit_state = {}
        return st

    def _xsit_note(self, content, stems):
        """무엇에 대한 말인지 모르고 들은 낱말: 그때 같이 있던 것과 겹치는 것만 남긴다(늘 같이 있던 것)."""
        st, scene = self._xsit(), self._scene_of(stems)
        for w in dict.fromkeys(content):
            row = st.get(w)
            if not isinstance(row, dict):
                st[w] = {"n": 1, "with": scene}
            else:
                row["n"] = int(row.get("n", 0) or 0) + 1
                row["with"] = sorted(set(row.get("with") or ()) & set(scene))

    def _xsit_referent(self, content, stems):
        """들은 낱말 중에, 들을 때마다 늘 같이 있던 것이 하나뿐이고 그게 지금 화면에 있는 것 — 그것(없으면 None)."""
        st, scene = self._xsit(), set(self._scene_of(stems))
        for w in content:
            row = st.get(w)
            if (isinstance(row, dict) and int(row.get("n", 0) or 0) >= 2 and len(row.get("with") or ()) == 1
                    and row["with"][0] in scene):
                return row["with"][0]
        return None

    # ───────────── 도와주는 말(귀띔) ─────────────

    @staticmethod
    def _in_view(env):
        """지금 화면에 보이는 이름들(제목 포함) — 사람과 같이 보고 있는 것."""
        scr = getattr(env, "screen", None) if env is not None else None
        if scr is None:
            return set()
        out = {scr.title} if scr.title else set()
        for t in scr.visible():
            out.add(scr.resolve(t) or t)
        return out

    def _referent(self, env, word, heard=None):
        """말에 나온 것을 화면에서 찾는다: 들은 그대로의 이름('개.txt'), 같은 이름, 없으면 그 말로 시작하는
        이름이 하나뿐이면 그것('개' → '개.txt')."""
        view = self._in_view(env)
        if heard and heard in view:
            return heard
        if word in view:
            return word
        cands = [n for n in view if isinstance(n, str) and n.startswith(word) and n.split(".")[0] == word]
        return cands[0] if len(cands) == 1 else word

    def _hear_recast(self, text, word):
        """내 말을 사람이 고쳐서 다시 말해 줬다: 그 말의 끝부분·소리와 말 틀을 배운다."""
        m, f = self._language()
        m.observe(text)
        segs = m.segments(text)
        # 내가 물은 말이 앞에 그대로 있으니, 그 뒤가 고쳐 준 끝부분이다(아직 끝부분을 못 나눠도)
        if segs and segs[0] != word and segs[0].startswith(word) and len(segs[0]) > len(word):
            segs = [word, "~" + segs[0][len(word):]] + segs[1:]
        self._speech.observe_sounds(segs)
        if word in segs:
            f.values[f.frame_of(segs, word)]          # 이런 틀도 있다는 걸 안다(같은 자리 끝부분 후보)
        self._clog(f"🔤 고쳐 준 말: '{text}'")

    def screen_status(self):
        """화면용: 진짜 화면 쓰기 상태(허락·멈춤·최근 조작). 화면 세상이 아니면 꺼짐."""
        env = getattr(self, "_env", None)
        if env is None or getattr(env.source, "kind", None) != "screen":
            return {"on": bool(SETTINGS.get('screen')), "active": False}
        return dict(env.status(), on=True, active=True)

    def answer_screen_permission(self, yes):
        """사람이 '컴퓨터 써도 돼?'에 대답했다."""
        self.note_user_here()        # 대답한 것도 사이트에서 한 일 — 같이 있음(⑦)
        env = getattr(self, "_env", None)
        if env is None or getattr(env.source, "kind", None) != "screen":
            return {"applied": False, "why": "진짜 화면을 쓰는 중이 아님"}
        with self.lock:
            env.answer_permission(bool(yes))
            self._clog("🖥 컴퓨터 써도 돼? → " + ("응" if yes else "안 돼"))
            self.save()
        return {"applied": True, "permission": env.permission}

    def questions_for_person(self):
        """화면용: 진짜 사람에게 물었는데 아직 대답 못 받은 것(오래된 것부터)."""
        q = getattr(self, "open_questions", None) or {}
        return [{"word": w, "asked": v.get("asked"), "tick": v.get("tick")}
                for w, v in sorted(q.items(), key=lambda x: x[1].get("tick") or 0)]

    def answer_question(self, word, text="", understood=True, who="human", save=True):
        """사람이 화면에서 아기 질문에 대답했다(또는 '못 알아듣겠어'). who: 대답한 사람(사이트의 사용자 'human',
        부모 자리의 올라마 'ollama' — 2026-12-09). 대답은 들은 것으로 기억하고(읽어서 확인), 그 말투가 통했는지 배운다.
        save=False: 걸음 사이에 올라마가 한 대답 — 저장은 live가 끝날 때 한 번에(대답마다 기억 파일을 다시 쓰지 않게)."""
        name = "올라마" if who == "ollama" else "사람"
        with self.lock:
            q = (getattr(self, "open_questions", None) or {}).pop(word, None)
            if q is None:
                return {"applied": False, "why": "그 말을 물어본 적 없음"}
            m, f = self._language()
            f.learn_ask(q.get("frame"), bool(understood))
            if q.get("said_self"):
                # 스스로 쳐서 물은 말이 통했나 — 대답 화면에 바로 대답하는 세상(가짜 부모)에서 배우던 것을 부모 자리(사용자·
                # 올라마)의 대답에서도(진행기록 146 — 전엔 부모 자리와 지내면 이걸 한 번도 못 배웠다)
                f.update(self.SELF_TALK, q["said_self"], bool(understood), self.lived, count_try=False)
            if not understood:
                self._clog(f"🤔 '{q.get('asked')}' — " + ("올라마가" if who == "ollama" else "사람이") + " 못 알아들음")
                if save:
                    self.save()
                return {"applied": True, "word": word, "understood": False}
            text = (text or "").strip() or "몰라"         # 화면에서 대답 없이 낸 것 = 사람이 '몰라'라고 한 것(화면 쪽)
            m.observe(text)
            for fr_ in self._question_frames_in(text, word):
                f.note_question(fr_)                       # 대답 속 물음꼴도 들은 물음(173 보탬 2)
            if not self._empty_reply(text):
                for sent in re.split(r"[.!?]\s*", text):
                    if sent.strip():
                        self._speech.observe(m.segments(sent))
            rec = {"text": text, "tick": self.lived, "from": who, "asked": q.get("asked"), "understood": True}
            page = self.read_pages.get(word)
            if page and not self._empty_reply(text):
                rec["matches_reading"] = (text == page.get("text"))
            self.heard_answers.setdefault(word, []).append(rec)
            if not self._empty_reply(text):
                self._note_shared(q.get("asked"), word, who)          # 알아듣고 알맹이 있게 대답함: 둘이 아는 것(156)
            self._note_answer_shape(q.get("frame"), word, text)
            self._heard_why(word, text)
            self._clog(f"👂 '{word}' {name}에게 들음: {text[:40]}")
            # 부모 자리(사용자·올라마)의 대답도 세상 속 사람의 대답처럼 듣는다(진행기록 152): 그 대답으로 가설을 확인하고, 그것을
            # 하던 일(스스로 궁금했던 것·가설 확인)이었으면 물어서 알맹이 있는 대답을 들었으니 한 것이다(Chouinard 2007). 전엔 이
            # 두 가지를 세상 속 대답(가짜 부모)에서만 해서, LLM 부모에게 '수'를 23번 물어 대답을 듣고도 그 일을 150걸음 못 끝냈다.
            self._hear_for_hypotheses(word, text, self.lived)
            g = self.current_goal or {}
            if (g.get("word") == word and g.get("from") in ("self", "retry", "hypothesis")
                    and not self._empty_reply(text)):
                self._finish_goal(True, "물어서 들음")
            if save:
                self.save()
            return {"applied": True, "word": word, "understood": True, "heard": text}

    def _hear_tone(self, text, good):
        """사람 목소리의 좋음/아님(타고난 신호). 같이 들린 말도 배운다. 주고받던 것이 있으면 그 결과로 배운다."""
        self._feel(self.EMO_TONE, "칭찬" if good else "아니라고 함")
        self._person_here(self.lived)
        m, f = self._language()
        m.observe(text)
        segs = m.segments(text)
        f.learn_tone(segs, good)
        pend = getattr(self, "pending_utterance", None) or {}
        if not pend:
            return
        did = ", ".join(o for _f, o in pend.get("did") or [])
        self._clog(("😊 " if good else "😕 ") + f"'{text}' — '{pend.get('text')}'에 {did} 한 게 "
                   + ("맞았다" if good else "아니었다"))
        if pend.get("word") and pend.get("source"):
            # '맞아·아니야'에 바로 이어 하는 말은 같은 이야기(_hear_utterance의 눈길 — 진행기록 142)
            self._last_topic = [pend["word"], pend["source"], self.lived]
        self._end_exchange(good)


    # ───────────── 보여 줬는데 반응이 없으면(말 없는 '아니') ─────────────

    def feedback(self, good, text=""):
        """사람이 누른 👍/👎: 방금 들은 말에 대해 해 본 것이 맞았는지(타고난 신호처럼).
        같이 쓴 글이 있으면 그 글의 말이 좋음/아님과 함께 나왔다는 것도 배운다."""
        with self.lock:
            pend = getattr(self, "pending_utterance", None) or {}
            if not pend:
                if text:
                    m, f = self._language()
                    f.learn_tone(m.segments(text), good)
                return {"applied": False, "why": "방금 들은 말이 없음"}
            label = text or ("👍" if good else "👎")
            self._hear_tone(label, good)
            self.save()
            return {"applied": True, "about": pend.get("text"), "option": pend.get("option"), "good": good}

    def _computer_chat(self, text):
        """컴퓨터 세상 채팅: 정해진 틀 없이, 배운 만큼 알아듣고 대답한다.
        (사람 글의 좋음/아님도 배운 단어로 짐작한다)"""
        m, f = self._language()
        segs = m.segments(text)
        pend = getattr(self, "pending_utterance", None) or {}
        tone = f.tone_of(segs)
        if pend and pend.get("source") == "human" and tone is not None:
            # 반응 말이 들어 있다: 방금 한 것에 대한 반응으로 듣는다. 반응 말만 반응 말로 배우고(글로 짐작한 반응이라 같이
            # 쓴 다른 말까지 반응 말로 배우지 않음), 다른 말이 더 있으면 그 말도 아래에서 듣는다('아니야, 고양이는 …' —
            # 고쳐 주는 말, '맞아, 이제 사과 찾아줘' — 새 부탁). 전에는 반응을 배운 뒤에 남은 말을 골라서 같이 쓴 말이
            # 모두 반응 말로 들어가 남는 말이 없었다(고쳐 준 말·새 부탁을 못 들음).
            words = [s for s in segs if not s.startswith("~")]
            react = [s for s in words if f.reaction_word(s)]
            self._hear_tone(text, tone)
            if len(react) == len(words):
                return {"say": "…", "source": "반응으로 알아들음",
                        "mind": ("좋다는 말로 들음" if tone else "아니라는 말로 들음")}
        env = self._active_world()
        with self.lock:
            self._in_chat = True                       # 이 말에 바로 하는 대답은 채팅 칸에 이미 보임
            try:
                got = self._hear_utterance(text, "human", env)
            finally:
                self._in_chat = False
            self.save()
        return got

    def live_one(self):
        self._require_valid_learning_state()
        # Discard only the obsolete transition context, not the saved memories.
        last_sim = next((e for e in reversed(self.episodes) if e.get("source") == "simulated_environment"), None)
        if last_sim is not None and last_sim.get("observation_schema") != OBS_SCHEMA:
            self.last_signal = None
        mood_before = self.mood
        w = self._active_world()
        goal_steps = None
        goal_cont = False
        # 오래 깨어 있었으면 잔다: 그동안 겪은 것을 다시 돌려 봐서 굳히고 정리한다
        self._maybe_sleep(self.lived)
        # 할 일이 없는데 심심해지면 못 푼 것·확인할 가설·몰랐던 것·자꾸 마주친 모르는 것 중 가장 궁금한 것을 하러 간다
        self._pick_problem(w)
        # 주의: 보이는 것 중 가장 궁금한 단어. 부탁받은 게 있으면 그걸 계속 마음에 둔다.
        self._computer_focus(w)
        # Nothing is learned between here and world.step: reuse identical
        # derived evidence instead of recomputing it for every imagined branch.
        self._frozen_choice = {}
        try:
            action, planned_steps, plan_origin = self.select_experiential_plan()
            if not (getattr(self, "current_goal", None) or {}).get("word"):
                action, planned_steps, plan_origin = self._imitate(w, action, planned_steps, plan_origin)
            if action == "ask" and self._nothing_new_to_share(w):
                # 그려 둔 길(계획)에 말 걸기가 이어져 있어도 나눌 새것이 없으면 걸지 않는다(158 — 길은 버리고 다시 고름).
                # 158 씨앗 13: 물음 칸에 낱말을 친 바로 다음 걸음에, 대답을 듣고 나서도 그려 둔 길대로 또 말을 걸어 '…'을 침.
                action, planned_steps, plan_origin = self.choose_action(), [], "unplanned"
            sg = getattr(self, "current_goal", None) or {}
            avoid_ = ()
            why_next = getattr(self, "_why_next", None)
            rt = getattr(self, "_retest", None)
            bn = getattr(self, "_body_next", None)
            stepping = False
            if bn:
                stepping = True                          # 들은 말에 몸 동작으로 반응하는 중
                self._body_next = None
                w.focus = self._referent(w, bn["word"], bn.get("heard"))
                action, planned_steps, plan_origin = bn["action"], [], "unplanned"
            elif sg.get("word") and (run_ := self._chunk_next(w, sg)):
                # 몸에 밴 동작이 이어지는 중: 다음 동작이 생각 없이 나온다
                action, planned_steps, plan_origin = run_, [], "unplanned"
            elif why_next and sg.get("from") not in self.PERSON_SOURCES:
                # 놀란 것: 사람에게 까닭을 묻는다(까닭을 묻는 말투를 배웠을 때)
                w.focus = why_next["word"]
                self._why_asking, self._why_next = why_next, None
                action, planned_steps, plan_origin = "ask", [], "unplanned"
            elif (rt and rt.get("armed") and w.screen.title == rt["where"]
                  and sg.get("from") not in self.PERSON_SOURCES):
                # 놀란 자리 그대로다: 그때 한 걸 다시 해 본다(또 그럴까?)
                if rt.get("focus"):
                    w.focus = rt["focus"]
                action, planned_steps, plan_origin = rt["redo"], [], "unplanned"
            elif (sg.get("word") and plan_origin == "continued" and planned_steps
                  and self.episodes and (self.episodes[-1].get("experiential_plan") or {}).get("goal") == sg["word"]
                  and not (self._no_progress(planned_steps[0]) and self._sees_what_it_seeks(w))):
                # 이 일을 하려고 세운 계획이 지금까지 내다본 대로 가는 중: 새로 세우지 않고 그대로 이어 간다. 끝까지 해 봐야
                # 그 계획이 맞았는지 알고, 안 맞았으면 그렇게 기억돼 다음엔 덜 고른다. (전에는 걸음마다 계획을 새로 세워서,
                # 첫걸음만 해 보고 마는 계획 — 대답 화면에서 '실행' 뒤 '뒤로' — 을 600걸음 가까이 되풀이했다)
                goal_cont = True
            elif sg.get("word"):
                # 이번에 실행해 봤는데 안 된 파일을 열어 놓았으면 또 실행하는 계획은 세우지 않는다
                goal_steps = self._goal_plan(tuple(avoid_) + (("run",) if self._at_no_run_file(w) else ()))
                if (goal_steps and not goal_steps[0].get("chunk")
                        and self._no_progress(goal_steps[0]) and self._sees_what_it_seeks(w)):
                    # 계획의 첫걸음이 지금 이 모습(화면 종류·찾던 것인지)으로 오는 걸음인데 이미 와 있고, 찾던 게 눈앞에 보인다:
                    # 그 계획은 두고 눈앞의 것에 손을 뻗는다(아래) — 전에는 찾기 결과 화면에서 다시 찾기만 스물다섯 번
                    # 되풀이하고 누르지 않았다
                    goal_steps = None
                if goal_steps and goal_steps[0].get("chunk"):
                    # 몸에 밴 덩어리를 한 걸음으로 골랐다: 덩어리째 한다(상상한 계획이 아니라서 계획으로 적거나 지켜보지 않음)
                    action, planned_steps, plan_origin = goal_steps[0]["action"], [], "unplanned"
                    self._chunk_pick = goal_steps[0]["chunk"]
                elif goal_steps:
                    action, planned_steps, plan_origin = goal_steps[0]["action"], goal_steps, "formed"
                    if not getattr(self, "_plan_watch", None):
                        # 이 계획이 내다본 대로 되는지 지켜본다(한 번에 하나)
                        self._plan_watch = {"tick": self.lived, "steps": goal_steps, "i": 0}
                elif self._sees_what_it_seeks(w):
                    # 찾던 게 눈앞에 보이면 손을 뻗는다 — 타고난 끌림(늘, 눌러 보니 딴 데로 간 것만 빼고 — 진행기록 138).
                    # 누를지 두 번 누를지(열기·실행)는 겪은 대로.
                    action, planned_steps, plan_origin = self._reach_action(w), [], "unplanned"
                elif (nav := self._map_route(w, sg["word"])):
                    # 가는 길(계획)이 안 떠오르고 눈앞에도 없다: 그걸 어디서 봤는지 떠올려 그쪽으로 간다(머릿속 지도)
                    action, planned_steps, plan_origin = nav, [], "unplanned"
                elif (talk := self._private_guide(w, sg)):
                    # 길이 안 떠오른다: 사람이 도와주며 하던 말을 나한테 해 보고, 그 말에 겪은 대로 몸이 반응한다(혼잣말 — ⑥).
                    # 할지는 해 보고 통했나로 배움(규칙 아님). 처음엔 소리 내서, 그 말로 여러 번 해내면 속으로.
                    action, planned_steps, plan_origin = talk, [], "unplanned"
                # (막힐 때 정해 둔 차례 — 도와 달라고 되묻기·늘 하던 길로 다시·가끔 다른 길·덜 해 본 방법 먼저 — 는
                # 2026-12-08에 뺌. 막히면 그때 겪은 대로 고른 행동을 한다)
            if sg.get("word") and not stepping:
                self._chunk_start(sg, action, avoid_)
            forecast = self.experience_forecasts()[action]
        finally:
            self._frozen_choice = None
        guess = tuple(forecast["prediction"]) if forecast["prediction"] is not None else None
        prev=self.last_signal
        years=self.lived/TICKS_PER_YEAR
        world_before = w.action_state()
        effect_prediction = self.action_effect_prediction(action, world_before)
        self._where_before = (getattr(w.screen, "title", None), w.focus)
        self._source_before = getattr(w.screen, "source", None)
        self._node_before = self._node_of(w.screen)
        self._names_before = [n for n in (w.screen.resolve(t) for t in w.screen.visible()) if n]
        # 누른 것: 마음에 둔 것이 화면에 있으면 그것, 없으면 맨 앞 것(누르기가 그렇게 고른다) — 지도에 '이걸 누르니 저리
        # 갔다'를 적을 때 쓴다(도착한 화면 제목만 보고 짐작하면 '귀국'·'귀국.txt'처럼 이름이 겹칠 때 엉뚱한 걸 적는다)
        self._pressed_before = (w.focus if w.focus in self._names_before
                                else (self._names_before[0] if self._names_before else None))
        if action == "ask":
            # 말하기(글자 치기): 무엇을 칠지는 스스로 말할 때 겪은 결과로 고른다(들어 본 묻는 말투에 넣기·낱말 따라 하기·
            # 읽은 것) — 사람이 알아듣고 대답해 주면 통한 것(2026-12-08 사용자: '말로 묻기'를 '글자 치기'로)
            why = getattr(self, "_why_asking", None)
            self._said_self = None
            if why and w.focus == why["word"]:
                w.ask_text, self._asked_frame = self._compose_question(w.focus, frame=why["frame"])
            else:
                w.ask_text, self._said_self = self._speak_self(w.focus, env=w)
            self._note_said(w.ask_text)               # 물음칸에 친 말도 말해 본 것(진행기록 148)
        elif action == "type" and hasattr(w, "keyboard_keys"):
            w.type_keys = self._hand_keys_for(w.focus, w)      # 손이 누를 글쇠(아는 글자만 제대로)
        actual,reward,heard_word,heard_lang=w.step(action, prev, years)
        actual = tuple(actual)
        demo_ = getattr(w, "last_demo", None)
        if action == "type" and not demo_ and getattr(w, "last_typed", None):
            self._learn_hand(w, w.focus)
        if demo_:
            # 사람이 직접 해 보이는 걸음: 내 손 대신 사람 손으로 화면이 움직였다 — 그 동작으로 화면이 어떻게 바뀌는지를 본다.
            # 내가 세운 계획은 해 보지 못했으니 맞았는지 틀렸는지로 치지 않는다.
            action = demo_["as"]
            planned_steps, plan_origin, goal_steps, goal_cont = [], "unplanned", None, False

        world_after = w.action_state()

        self._learn_action_effect(action, world_before, world_after)

        features = tuple(sorted(set(w.last_vision or ()) |
                                set(w.last_audio or ())))
        # Reference media is not a fresh physical observation. Keep it separate
        # from the simulator transition, even on its first retrieval.
        media_sources = (w.last_vision_source, w.last_audio_source)
        reference_media = any(media_sources)
        if reference_media:
            actual = tuple(v for v in actual if v not in features)
        # Evaluate the issued distribution before learning this outcome. Keep
        # exact prediction metrics separate from learned relational agreement.
        agreement = None
        if forecast["alternatives"]:
            agreement = sum(a["weight"] * (1.0 if set(actual) == set(a["signal"]) else self.sensory_similarity(actual, a["signal"]))
                            for a in forecast["alternatives"])
        # 0단계 패턴 + 적중
        status="new"; stable=0.0
        if guess is not None:
            self.chances+=1
            if set(guess)==set(actual): self.hits+=1; status="hit"; stable=1.0
            else: status="miss"; stable=-0.5
        k=self._key()
        first=(k is not None and actual not in self.memory[k])
        if k is not None: self.memory[k][actual]+=1
        self.hist.append(actual)
        if not demo_:
            self._notice_surprise(w, action, forecast, agreement, actual, k)
            if agreement is not None:
                where = (getattr(self, "_where_before", None) or (None, None))[0]
                region = self._region_of(where) or (f"화면:{world_before.get('screen')}" if world_before else None)
                self._lp().record(region, 1.0 - agreement)     # 이 곳에서 예측이 얼마나 틀렸나

        # 1단계 기분 = 예측안정 + 호기심 + (2단계)행동보상
        # Continuous relational feedback affects internal state even when
        # alternatives tie; absence of evidence is not a prediction error.
        if agreement is not None:
            stable = 1.5 * agreement - 0.5
        feeling=0.5*stable + 0.2*(1.0 if first else 0.0)
        self.mood=0.8*self.mood+0.2*feeling
        self.mood_sum+=self.mood

        # (예전 빛·소리 세상의 숨은 보상으로 배우던 것 — 흔적·보상 나누기·성장 곡선 — 은 2026-12-09에 뺌)

        # Learn associations only from available sensory evidence, never catalogue IDs.
        # Learn from the observed simulator signal, excluding cached media features.
        self._learn_sensory_context(set(actual) - set(features))
        full_path = planned_steps
        if plan_origin == "continued" and self.episodes:
            full_path = self.episodes[-1].get("experiential_plan", {}).get("full_path", planned_steps)
        outcome = None
        # Plans predict the simulator signal only. Reference-media features were
        # removed from `actual` above, so the simulator part is still a real
        # executed observation and can confirm or refute the plan.
        if planned_steps:
            if set(planned_steps[0]["after"]) != set(actual):
                outcome = "failed"
            elif len(planned_steps) == 1:
                outcome = "completed"
            else:
                outcome = "pending"
        self.episodes.append({
            "tick":self.lived+1,
            "action":action,
            "experiential_plan": {"source": "imagined", "origin": plan_origin,
                "full_path": full_path, "outcome": outcome,
                "executed_steps": (len(full_path) - len(planned_steps) + 1)
                    if planned_steps else None,
                "expected": planned_steps[0]["after"] if planned_steps else None,
                "destination": planned_steps[-1]["after"] if planned_steps else None,
                "matched": bool(planned_steps and
                    set(planned_steps[0]["after"]) == set(actual)),
                "destination_reached": (set(planned_steps[-1]["after"]) == set(actual)) if planned_steps else None,
                "remaining": planned_steps[1:] if planned_steps and
                    set(planned_steps[0]["after"]) == set(actual) else []},
            "before":list(prev) if prev is not None else None,
            "after":list(actual),
            "reward":None,
            "developmental_forecast": {k: forecast[k] for k in ("support", "state_support", "exploration_weight", "prediction", "reliability")},
            "action_representation_match": agreement,
            "action_forecast_evidence": forecast["alternatives"],
            "mood_before_action": mood_before,
            "mood_after_action": self.mood,
            "object":None,
            "observation_schema":OBS_SCHEMA,
            "reference_media": reference_media,
            "heard_word":heard_word,
            "heard_lang":heard_lang,
            "vision":list(w.last_vision) if w.last_vision else None,
            "audio":list(w.last_audio) if w.last_audio else None,
            "source":"simulated_environment",
            "executed_action": action,
            "world_before": world_before, "world_after": world_after,
            "action_effect_prediction": effect_prediction,
            "action_effect_correct": {f: p["prediction"] == str(world_after[f]) for f,p in effect_prediction.items() if p["prediction"] is not None},
            "prediction_before_action": list(guess) if guess is not None else None,
            "prediction_correct": set(guess) == set(actual) if guess is not None else None,
            "vision_source":w.last_vision_source if w.last_vision else None,
            "audio_source":w.last_audio_source if w.last_audio else None,
            "word_source":"simulated_environment_speech" if heard_word else None,
        })
        self.episodes[-1]["environment"] = "computer:" + getattr(w.source, "kind", "?")
        self.episodes[-1]["focus"] = w.focus
        self.episodes[-1]["screen_title"] = w.screen.title
        if goal_steps or goal_cont:
            self.episodes[-1]["experiential_plan"]["goal"] = self.current_goal.get("word")
        self._remember(self.episodes[-1])
        self.last_signal=actual; self.last_action=action; self.lived+=1
        self._after_computer_step(w, action)
        if status=="hit": self.last_feeling="안정"
        elif first: self.last_feeling="호기심"
        elif status=="miss": self.last_feeling="어긋남"
        else: self.last_feeling="덤덤"

        return {"t":self.lived,"seen":list(actual),
                "guess":list(guess) if guess else None,"status":status,
                "action":action,"reward":None,
                "mood":round(self.mood,3),"feeling":self.last_feeling}

    def say(self, obj, lang="ko"):
        """사물을 주면 그 언어로 말한다. 모르면 옹알이.
           새 정보가 있으면 새 걸 먼저(현재값), 옛날 건 history에 보관."""
        # 새 정보(current) 우선
        cur = getattr(self, "word_current", {})
        if obj in cur and lang in cur.get(obj, {}):
            return cur[obj][lang], True
        if obj in self.word_link and lang in self.word_link[obj] and self.word_link[obj][lang]:
            wl=self.word_link[obj][lang]
            return max(wl, key=wl.get), True
        return random.choice(BABBLE), False


    def teach(self, obj, word, lang="ko", times=1):
        """Record one explicit teaching event, not fabricated repetitions.

        ``times`` is retained for legacy callers but a single API invocation
        is only one teaching encounter. Repetition requires separate events.
        """
        self._require_valid_learning_state()
        if not isinstance(obj, str) or not obj.strip() or not isinstance(word, str) or not word.strip():
            raise ValueError("object and word must be non-empty strings")
        obj, word = obj.strip(), word.strip()
        if not isinstance(lang, str) or not lang.strip():
            raise ValueError("language must be a non-empty string")
        lang = lang.strip()
        self.word_link[obj][lang][word] += 1
        if not hasattr(self, "teaching_events"):
            self.teaching_events = []
        self.teaching_events.append({"tick": self.lived, "object": obj,
                                     "word": word, "lang": lang,
                                     "source": "explicit_human_teaching",
                                     "counted_encounters": 1})
        self.words_known = self._count_known()
        return self.word_link[obj][lang][word]

    @staticmethod
    def _observation_fingerprint(signal, obj, word, lang, modality, source):
        """Canonical, stable digest of the *reported* sensory encounter."""
        payload = [list(signal), obj.strip(), word.strip(), lang.strip(), modality, source]
        encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def enable_disk_event_ledger(self, path):
        """Migrate known event IDs/digests into a durable SQLite index.

        Explicit opt-in: existing JSON memories are never silently rewritten.
        Keep the in-memory ledger intact until migration transaction commits.
        """
        path = os.path.abspath(os.fspath(path))
        if not os.path.isdir(os.path.dirname(path)):
            raise FileNotFoundError(os.path.dirname(path))
        with sqlite3.connect(path, timeout=30) as conn:
            conn.execute("PRAGMA synchronous=FULL")
            conn.execute("CREATE TABLE IF NOT EXISTS events (event_id TEXT PRIMARY KEY, fingerprint TEXT)")
            rows = [(eid, self.observed_event_fingerprints.get(eid))
                    for eid in self.observed_event_ids]
            conn.executemany("INSERT OR IGNORE INTO events VALUES (?, ?)", rows)
            for eid, fp in rows:
                if fp:
                    existing = conn.execute("SELECT fingerprint FROM events WHERE event_id=?", (eid,)).fetchone()
                    if existing and existing[0] not in (None, fp):
                        raise ValueError("ledger fingerprint conflict for " + eid)
                    conn.execute("UPDATE events SET fingerprint=? WHERE event_id=? AND fingerprint IS NULL", (fp, eid))
        self._event_ledger_path = path
        # Detailed observations remain in memory; only the unbounded replay index is evicted.
        self.observed_event_ids.clear()
        self.observed_event_fingerprints.clear()

    @staticmethod
    def _check_ledger_identity(conn, expected):
        table = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='ledger_identity'").fetchone()
        rows = conn.execute("SELECT id FROM ledger_identity").fetchall() if table else []
        if expected is None and not table:
            return  # Legacy ledgers remain readable.
        if rows != [(expected,)]:
            raise RuntimeError("ledger identity mismatch")

    def _open_existing_event_ledger(self):
        """Never create an empty replay ledger after loss of its backing file.

        URI mode=rw refuses a missing database; checking its schema also rejects
        accidental replacement with an unrelated SQLite file.
        """
        from pathlib import Path
        path = Path(self._event_ledger_path)
        if not path.is_file():
            raise FileNotFoundError("event ledger missing: " + str(path))
        conn = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=30)
        try:
            schema = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='events'").fetchone()
            if schema is None:
                raise RuntimeError("event ledger schema missing: " + str(path))
            self._check_ledger_identity(conn, getattr(self, "_ledger_identity", None))
        except BaseException:
            conn.close()
            raise
        return conn

    def _ledger_lookup(self, event_id):
        if self._event_ledger_path is None:
            return None
        active = getattr(self, "_durable_connection", None)
        if active is not None:
            row = active.execute("SELECT fingerprint FROM events WHERE event_id=?", (event_id,)).fetchone()
            return (True, row[0]) if row else None
        with self._open_existing_event_ledger() as conn:
            row = conn.execute("SELECT fingerprint FROM events WHERE event_id=?", (event_id,)).fetchone()
        return (True, row[0]) if row else None

    def _ledger_checkpoint_snapshot(self):
        """Read count and digest from one SQLite read transaction.

        Two independent queries on different connections can observe different
        ledger generations if an event is inserted between them. A consistent
        pair is essential for subsequent fail-closed restore validation.
        """
        if self._event_ledger_path is None:
            return None, None
        digest = hashlib.sha256()
        with self._open_existing_event_ledger() as conn:
            conn.execute("BEGIN")  # Pin one WAL/read snapshot for both queries.
            try:
                count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
                for event_id, fingerprint in conn.execute(
                        "SELECT event_id, fingerprint FROM events ORDER BY event_id"):
                    for field in (event_id, fingerprint):
                        payload = ("" if field is None else field).encode("utf-8")
                        digest.update(len(payload).to_bytes(8, "big"))
                        digest.update(payload)
                        digest.update(b"\x01" if field is None else b"\x00")
            finally:
                conn.rollback()  # End read transaction without modifying ledger.
        return count, digest.hexdigest()

    def _ledger_record(self, event_id, fingerprint):
        if self._event_ledger_path is None:
            return
        active = getattr(self, "_durable_connection", None)
        if active is not None:
            active.execute("INSERT INTO events VALUES (?, ?)", (event_id, fingerprint))
            return
        with self._open_existing_event_ledger() as conn:
            conn.execute("PRAGMA synchronous=FULL")
            conn.execute("INSERT INTO events VALUES (?, ?)", (event_id, fingerprint))

    @staticmethod
    def _transaction_checkpoint(conn):
        digest = hashlib.sha256()
        count = 0
        for row in conn.execute("SELECT event_id, fingerprint FROM events ORDER BY event_id"):
            count += 1
            for field in row:
                payload = ("" if field is None else field).encode("utf-8")
                digest.update(len(payload).to_bytes(8, "big"))
                digest.update(payload)
                digest.update(b"\x01" if field is None else b"\x00")
        return count, digest.hexdigest()

    @staticmethod
    def _snapshot_digest(payload):
        # Canonical digest ignores JSON whitespace and object key order.
        return hashlib.sha256(json.dumps(json.loads(payload), sort_keys=True,
                                         ensure_ascii=False).encode("utf-8")).hexdigest()

    def _commit_learning_snapshot(self, conn, payload, previous):
        """Record committed ancestry independently of sensory event count."""
        conn.execute("CREATE TABLE IF NOT EXISTS snapshot_ancestry (digest TEXT PRIMARY KEY, generation INTEGER NOT NULL)")
        if previous is not None:
            conn.execute("INSERT OR IGNORE INTO snapshot_ancestry VALUES (?, 0)",
                         (self._snapshot_digest(previous),))
        generation = conn.execute("SELECT COALESCE(MAX(generation), -1)+1 FROM snapshot_ancestry").fetchone()[0]
        conn.execute("INSERT OR IGNORE INTO snapshot_ancestry VALUES (?, ?)",
                     (self._snapshot_digest(payload), generation))
        conn.execute("INSERT OR REPLACE INTO learning_snapshot VALUES (1, ?)", (payload,))

    def _save_general_durable(self):
        """Commit ordinary learning at the existing save boundary, before JSON."""
        from contextlib import closing
        with closing(self._open_existing_event_ledger()) as conn:
            try:
                conn.execute("PRAGMA synchronous=FULL")
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute("SELECT payload FROM learning_snapshot WHERE id=1").fetchone()
                if not row or hashlib.sha256(row[0].encode("utf-8")).hexdigest() != getattr(self, "_durable_snapshot_token", None):
                    raise RuntimeError("durable snapshot changed; reload before saving")
                previous = json.loads(row[0])
                checkpoint = self._transaction_checkpoint(conn)
                if checkpoint != (previous.get("event_ledger_checkpoint_count"), previous.get("event_ledger_checkpoint_digest")):
                    raise RuntimeError("ledger changed outside durable learning")
                payload = json.dumps(self._memory_snapshot(checkpoint), ensure_ascii=False)
                if self._snapshot_digest(payload) != self._snapshot_digest(row[0]):
                    self._commit_learning_snapshot(conn, payload, row[0])
                else:
                    payload = row[0]
                conn.commit()
                self._durable_snapshot_token = hashlib.sha256(payload.encode("utf-8")).hexdigest()
                return json.loads(payload)
            except BaseException:
                conn.rollback()
                self._durable_failed = True
                raise

    def load_durable_observation(self, path):
        """Explicit recovery; never overwrite the user's JSON memory file."""
        from pathlib import Path
        path = str(Path(path).resolve())
        conn = sqlite3.connect(Path(path).as_uri() + "?mode=ro", uri=True)
        try:
            row = conn.execute("SELECT payload FROM learning_snapshot WHERE id=1").fetchone()
        finally:
            conn.close()
        if row is None:
            return False
        data = json.loads(row[0])
        if data.get("event_ledger_path") != path:
            raise RuntimeError("durable snapshot ledger path mismatch")
        result = self._load_memory_snapshot(data)
        self._durable_snapshot_token = hashlib.sha256(row[0].encode("utf-8")).hexdigest()
        self._durable_failed = False
        return result

    def _previous_attention_observation(self, modality, source, tick, capture_session=None):
        """Bridge only uninterrupted passive camera/microphone observations.

        A missing tick (action, teaching, or unknown history) breaks continuity.
        External reports are not interchangeable with the device attention loop.
        """
        devices = {('vision', 'camera'), ('audio', 'microphone')}
        for row in reversed(self.unlabeled_observations):
            if row['tick'] != tick - 1 or row.get('capture_session') != capture_session:
                break
            pair = (row['modality'], row['reported_source'])
            if pair == (modality, source):
                return row
            if pair not in devices or (modality, source) not in devices:
                break
            tick = row['tick']
        return None

    def attention_stream_forecast(self, features, modality, source):
        """Predict next sampled encounter, not the next physical instant."""
        votes = defaultdict(float)
        previous = None
        last_tick = None
        last_session = None
        devices = {('vision', 'camera'), ('audio', 'microphone')}
        for row in self.unlabeled_observations:
            pair = (row['modality'], row['reported_source'])
            if last_tick is None or row['tick'] != last_tick + 1 or pair not in devices or row.get('capture_session') != last_session:
                previous = None
            last_tick = row['tick']
            last_session = row.get('capture_session')
            if pair != (modality, source):
                continue
            if previous is not None:
                weight = self.sensory_similarity(features, previous['features'], stream=modality + ':' + source)
                if weight > 0:
                    votes[tuple(sorted(set(row['features'])))] += weight
            previous = row
        total = sum(votes.values())
        return {'support': total, 'alternatives': [{'features': list(k), 'probability': v / total}
                for k, v in sorted(votes.items())] if total else []}

    def cross_sensory_forecast(self, features, modality, source, target):
        """Recall adjacent cross-device observations, not simultaneous events or causes."""
        devices = {('vision', 'camera'), ('audio', 'microphone')}
        origin = (modality, source)
        if origin not in devices or target not in devices or origin == target:
            return {'support': 0.0, 'alternatives': []}
        votes = defaultdict(float)
        previous = None
        for row in self.unlabeled_observations:
            pair = (row['modality'], row['reported_source'])
            if (previous and pair == target and previous['tick'] + 1 == row['tick']
                    and previous.get('capture_session') == row.get('capture_session')
                    and (previous['modality'], previous['reported_source']) == origin):
                weight = self.sensory_similarity(features, previous['features'], stream=modality + ':' + source)
                if weight > 0:
                    votes[tuple(sorted(set(row['features'])))] += weight
            previous = row
        total = sum(votes.values())
        return {'support': total, 'alternatives': [{'features': list(k), 'probability': v / total}
                for k, v in sorted(votes.items())] if total else []}

    def sensory_interval_evidence(self, features, modality, source, target):
        """Observed completion-to-completion intervals, not physical event durations.

        Missing legacy timestamps and different sessions contribute no timing evidence.
        The same learned similarity used for sensory prediction weights each interval.
        """
        evidence = []
        previous = None
        for row in self.unlabeled_observations:
            if (previous and (previous['modality'], previous['reported_source']) == (modality, source)
                    and (row['modality'], row['reported_source']) == tuple(target)
                    and row['tick'] == previous['tick'] + 1
                    and row.get('capture_session') is not None
                    and row.get('capture_session') == previous.get('capture_session')
                    and row.get('capture_elapsed') is not None
                    and previous.get('capture_elapsed') is not None):
                weight = self.sensory_similarity(features, previous['features'], stream=modality + ':' + source)
                if weight > 0:
                    evidence.append({'seconds': row['capture_elapsed'] - previous['capture_elapsed'],
                                     'weight': weight, 'features': sorted(set(row['features'])),
                                     'event_id': row['event_id']})
            previous = row
        return evidence

    def sensory_timed_forecast(self, features, modality, source, target):
        """Empirical joint forecast of next capture features and elapsed interval.

        Intervals describe sampling, not physical event times. No timing evidence
        means no forecast; retain individual alternatives and their provenance.
        """
        rows = self.sensory_interval_evidence(features, modality, source, target)
        total = sum(r['weight'] for r in rows)
        return {'support': total, 'alternatives': [dict(r, probability=r['weight']/total)
                for r in rows] if total else []}

    def passive_feature_forecast(self, features, modality, source):
        """Soft next-observation alternatives from earlier adjacent encounters.

        No cluster cutoff or label is used. This is associative prediction,
        not a causal model. Support is fractional similarity mass.
        """
        stream = modality + ":" + source
        votes = defaultdict(float)
        previous = None
        for row in self.unlabeled_observations:
            if row["modality"] != modality or row["reported_source"] != source:
                previous = None
                continue
            if previous is not None and previous["tick"] + 1 == row["tick"] and previous.get("capture_session") == row.get("capture_session"):
                weight = self.sensory_similarity(features, previous["features"], stream=stream)
                if weight > 0:
                    votes[tuple(sorted(set(row["features"])))] += weight
            previous = row
        total = sum(votes.values())
        return {"support": total, "alternatives": [
            {"features": list(key), "probability": weight / total}
            for key, weight in sorted(votes.items())]} if total else {"support": 0.0, "alternatives": []}

    def _learn_passive_transition(self, record):
        key = record["modality"] + ":" + record["reported_source"]
        model = self.passive_prediction.setdefault(key, {
            "last": None, "transitions": {}, "attempts": 0, "hits": 0})
        previous = model["last"]
        actual = record["cluster_id"]
        # Only adjacent experiences: do not bridge actions, labels or other streams.
        if previous and previous["tick"] + 1 == record["tick"] and previous.get("capture_session") == record.get("capture_session"):
            counts = model["transitions"].setdefault(previous["cluster_id"], {})
            highest = max(counts.values(), default=0)
            leaders = [k for k, v in counts.items() if v == highest]
            predicted = leaders[0] if len(leaders) == 1 else None
            record["prediction"] = {"previous_event_id": previous["event_id"],
                "predicted_cluster": predicted, "actual_cluster": actual,
                "correct": predicted == actual if predicted is not None else None,
                "prior_support": highest}
            if predicted is not None:
                model["attempts"] += 1
                model["hits"] += int(predicted == actual)
            counts[actual] = counts.get(actual, 0) + 1
        model["last"] = {k: record[k] for k in ("tick", "event_id", "cluster_id", "capture_session") if k in record}

    def observe_unlabeled(self, signal, *, event_id, modality, source, capture_session=None, capture_elapsed=None):
        """Passive sensory encounter: no invented action, reward or word."""
        self._require_valid_learning_state()
        if not isinstance(event_id, str) or not event_id.strip():
            raise ValueError("event_id required")
        if modality not in ("vision", "audio", "multimodal") or source not in ("camera", "microphone", "external_sensor"):
            raise ValueError("invalid modality or source")
        if not isinstance(signal, (list, tuple)) or not signal or not all(isinstance(v, str) and v.strip() for v in signal):
            raise ValueError("invalid features")
        event_id = event_id.strip()
        if capture_session is not None and (not isinstance(capture_session, str) or not capture_session.strip() or (modality, source) not in {('vision', 'camera'), ('audio', 'microphone')}):
            raise ValueError("invalid capture session")
        if capture_elapsed is not None:
            import math
            if (capture_session is None or isinstance(capture_elapsed, bool)
                    or not isinstance(capture_elapsed, (int, float))
                    or not math.isfinite(capture_elapsed) or capture_elapsed < 0):
                raise ValueError("invalid capture elapsed time")
        identity = ["unlabeled", list(signal), modality, source]
        if capture_session is not None:
            identity.append(capture_session)
        if capture_elapsed is not None:
            identity.append(capture_elapsed)
        fingerprint = hashlib.sha256(json.dumps(identity, ensure_ascii=False).encode()).hexdigest()
        hit = self._ledger_lookup(event_id)
        if hit is not None or event_id in self.observed_event_ids:
            old = hit[1] if hit else self.observed_event_fingerprints.get(event_id)
            if old and old != fingerprint:
                self.last_replay_conflict = {"event_id": event_id, "reason": "conflicting_observation_or_provenance"}
            return False
        if capture_elapsed is not None:
            prior = next((r for r in reversed(self.unlabeled_observations)
                          if r.get('capture_session') == capture_session), None)
            if prior and prior.get('capture_elapsed') is not None and capture_elapsed < prior['capture_elapsed']:
                raise ValueError("capture clock moved backwards")
        features = set(signal)
        # Reuse a stable episodic anchor only for identical observations.
        # Graded learned relations remain available without asserting identity.
        cluster = self._matching_passive_cluster(signal, modality, source) or event_id
        record = {"event_id": event_id, "tick": self.lived + 1, "features": list(signal),
                  "modality": modality, "reported_source": source, "cluster_id": cluster,
                  "label_source": None, "capture_session": capture_session}
        if capture_elapsed is not None:
            record["capture_elapsed"] = capture_elapsed
        self._ledger_record(event_id, fingerprint)
        if self._event_ledger_path is None:
            self.observed_event_ids.append(event_id)
            self.observed_event_fingerprints[event_id] = fingerprint
        # Score the forecast before learning this encounter or its transition.
        previous = self.unlabeled_observations[-1] if self.unlabeled_observations else None
        if (previous and previous["tick"] + 1 == record["tick"]
                and previous.get("capture_session") == capture_session
                and previous["modality"] == modality and previous["reported_source"] == source):
            pending = self.pending_sensory_forecast
            forecast = pending.get("forecast", {}) if (
                pending.get("event_id") == previous["event_id"]
                and pending.get("target_tick") == record["tick"]
                and pending.get("modality") == modality
                and pending.get("source") == source) else {}
            if forecast.get("alternatives"):
                actual = sorted(features)
                probability = next((a["probability"] for a in forecast["alternatives"]
                                    if a["features"] == actual), 0.0)
                record["feature_prediction"] = {**forecast, "actual": actual,
                    "actual_probability": probability, "previous_event_id": previous["event_id"],
                    "issued_tick": pending["target_tick"] - 1}
        stream = modality + ':' + source
        if (modality, source) in {('vision', 'camera'), ('audio', 'microphone')}:
            previous_stream = self._previous_attention_observation(modality, source, record['tick'], capture_session)
            issued = self.pending_attention_forecasts.get(stream, {})
            if previous_stream and issued.get('event_id') == previous_stream['event_id']:
                forecast = issued['forecast']
                if forecast['alternatives']:
                    actual = sorted(features)
                    record['attention_prediction'] = {**forecast, 'actual': actual,
                        'actual_probability': next((a['probability'] for a in forecast['alternatives'] if a['features'] == actual), 0.0),
                        'issued_tick': issued['issued_tick'], 'previous_event_id': issued['event_id']}
        cross = self.pending_cross_forecast
        if (previous and previous.get('capture_session') == capture_session and cross.get('event_id') == previous['event_id']
                and cross.get('target_tick') == record['tick']
                and cross.get('target') == [modality, source]):
            forecast = cross['forecast']
            if forecast['alternatives']:
                actual = sorted(features)
                record['cross_prediction'] = {**forecast, 'actual': actual,
                    'actual_probability': next((a['probability'] for a in forecast['alternatives'] if a['features'] == actual), 0.0),
                    'previous_event_id': previous['event_id'], 'issued_tick': record['tick'] - 1}
        # Evaluate only a forecast issued before this capture, within its session.
        if (previous and capture_session is not None and capture_elapsed is not None
                and previous.get('capture_session') == capture_session
                and previous.get('capture_elapsed') is not None
                and previous['tick'] + 1 == record['tick']):
            pending = self.pending_sensory_forecast
            timed = pending.get('timed', {}).get(stream, {})
            if (pending.get('event_id') == previous['event_id']
                    and pending.get('target_tick') == record['tick'] and timed.get('alternatives')):
                actual_seconds = capture_elapsed - previous['capture_elapsed']
                actual = sorted(features)
                alternatives = timed['alternatives']
                # Expected absolute timing error, normalized by observed scale.
                matching = [a for a in alternatives if a['features'] == actual]
                # A known outcome has its own interval distribution. Unknown
                # outcomes retain the marginal timing error as diagnostic evidence.
                timing_rows = matching or alternatives
                mass = sum(a['probability'] for a in timing_rows)
                error = sum(a['probability'] * abs(a['seconds'] - actual_seconds)
                            / max(a['seconds'], actual_seconds, 1e-12) for a in timing_rows) / mass
                record['timed_prediction'] = {**timed, 'actual_seconds': actual_seconds,
                    'actual': actual, 'actual_probability': sum(a['probability'] for a in alternatives
                    if a['features'] == actual), 'timing_error': error,
                    'previous_event_id': previous['event_id'], 'issued_tick': previous['tick']}
        # Evaluate graded outcome resemblance using only the representation
        # available before learning this encounter. Keep exact probability
        # separately: resemblance is not probability of the observed event.
        for key in ('feature_prediction', 'attention_prediction', 'cross_prediction'):
            evaluation = record.get(key)
            if evaluation is not None:
                evaluation['representation_match'] = sum(
                    a['probability'] * self.sensory_similarity(features, a['features'], stream=stream,
                        contexts=evaluation.get('issued_contexts'))
                    for a in evaluation['alternatives'])
                evaluation['representation_basis'] = ('issuance' if 'issued_contexts' in evaluation else 'legacy_pre_observation')
                evaluation.pop('issued_contexts', None)
        # Retrieve language associations before this observation changes the representation.
        # These are hypotheses from human annotations, never observed speech.
        record["word_hypotheses_at_observation"] = self.reported_language_evidence(signal, modality, source)
        self._learn_passive_transition(record)
        self._learn_sensory_context(signal, stream=modality + ":" + source)
        self.unlabeled_observations.append(record)
        self.lived += 1
        # Issue the next forecast now, before the next observation exists.
        self.pending_sensory_forecast = {
            "event_id": event_id, "target_tick": self.lived + 1,
            "modality": modality, "source": source,
            "forecast": self._freeze_sensory_forecast(self.passive_feature_forecast(signal, modality, source), stream)}
        if (modality, source) in {('vision', 'camera'), ('audio', 'microphone')}:
            self.pending_attention_forecasts[stream] = {'event_id': event_id, 'issued_tick': self.lived,
                'forecast': self._freeze_sensory_forecast(self.attention_stream_forecast(signal, modality, source), stream)}
        if capture_session is not None and capture_elapsed is not None:
            self.pending_sensory_forecast['timed'] = {
                m + ':' + src: self.sensory_timed_forecast(signal, modality, source, (m, src))
                for m, src in (('vision', 'camera'), ('audio', 'microphone'))}
        self.pending_cross_forecast = {}
        devices = {('vision', 'camera'), ('audio', 'microphone')}
        if (modality, source) in devices:
            target = next(iter(devices - {(modality, source)}))
            self.pending_cross_forecast = {'event_id': event_id, 'target_tick': self.lived + 1,
                'target': list(target), 'capture_session': capture_session, 'forecast': self._freeze_sensory_forecast(self.cross_sensory_forecast(signal, modality, source, target), ':'.join(target))}
        self.episodes.append({**record, "source": "externally_reported_sensor", "action": None,
                              "object": None, "heard_word": None, "after": list(signal), "reward": 0.0})
        self._remember(self.episodes[-1])
        return True

    def reported_language_evidence(self, features, modality, source):
        """Retain graded, source-specific annotation evidence without a known-word cutoff."""
        stream = modality + ":" + source
        groups = defaultdict(lambda: defaultdict(list))
        seen = set()
        for row in self.labeled_observations:
            if row.get("superseded_by") or row.get("modality") != modality or row.get("reported_source") != source:
                continue
            event_id = row.get("event_id")
            if not event_id or event_id in seen:
                continue
            seen.add(event_id)
            weight = self.sensory_similarity(features, row["features"], stream=stream)
            if weight > 0:
                groups[row["lang"]][row["word"]].append({"event_id": event_id, "similarity": weight})
        result = {}
        for lang, words in groups.items():
            support = {word: sum(e["similarity"] for e in rows) for word, rows in words.items()}
            total = sum(support.values())
            result[lang] = {"support": total, "candidates": [
                {"word": word, "relative_weight": support[word] / total, "evidence": words[word]}
                for word in sorted(words)], "basis": "human_annotation_not_observed_speech"}
        return result

    def _matching_passive_cluster(self, signal, modality, source):
        # Legacy cluster IDs are retained as historical anchors. Never merge
        # distinct feature sets solely because of a developer-selected cutoff.
        matches = {row["cluster_id"] for row in self.unlabeled_observations
                   if row["modality"] == modality and row["reported_source"] == source
                   and set(row["features"]) == set(signal)}
        return next(iter(matches)) if len(matches) == 1 else None


    def _wonder(self, thing):
        """모르는 것을 만나면 궁금해한다. 궁금한 것 목록에 담고 횟수를 센다.
           (자주 만나는 모르는 것일수록 더 궁금해진다 = 우선 배운다.)
           이미 알아낸 것(읽은 것·열어 본 폴더·스스로 잡아서 해낸 일)은 또 마주쳐도 더 궁금해지지 않는다(진행기록 150):
           4개월 반 아기는 처음엔 익숙한 것을 더 보다가 그것을 다 익힌 뒤엔 새것을 더 봤고(Roder·Bushnell·Sasseville
           2000), 아이들은 어떻게 되는지 확실히 본 장난감보다 새 장난감을 더 가지고 놀았다(Schulz & Bonawitz 2007). 화면에서
           볼 때·사람이 하는 걸 볼 때는 전부터 읽은 것을 뺐지만, 들을 때와 대답 화면에선 안 빼서, 열어 본 '내파일'을
           물을 때마다 대답 화면에 그 이름이 다시 보여 궁금함이 늘어, 할 일 없는 동안 '내파일'을 17번 연달아 물었다."""
        if not hasattr(self, "curiosity"):
            self.curiosity = {}            # 모르는 것 -> 만난 횟수(궁금한 정도)
        if not thing or not thing.strip():
            return
        if self._bound_piece(thing):
            # 혼자 서지 못하는 조각(줄기 — 166)은 모르는 낱말이 아니다(진행기록 168): 2500걸음 산 아기(166 이어 살기 씨앗 13)의
            # 궁금함 맨 위가 '있'(28)이었고 스스로 '있'을 찾으러 가서 150걸음 못 찾고 그만둠 — 들을 때마다 눈길이 가서. 우리말
            # 아이는 '있어'·'있네'를 한 낱말처럼 쓰지(Choi 1991 — 166) 끝부분 없는 '있'을 낱말로 묻거나 찾지 않는다.
            return
        if self._explored(thing):
            return
        self.curiosity[thing] = self.curiosity.get(thing, 0) + 1

    def _explored(self, thing):
        """이미 알아낸 것인가: 읽었거나, 폴더를 열어 봤거나, 스스로 잡아서 해낸 일('사전.exe'와 '사전'은 하나)."""
        if thing in (getattr(self, "read_pages", None) or {}):
            return True
        if ((getattr(self, "grounding", None) or {}).get(thing) or {}).get("열어봄"):
            return True
        stem = str(thing).rsplit(".", 1)[0]
        for p in getattr(self, "solved_problems", None) or []:
            w = p.get("word") if isinstance(p, dict) else None
            if w and (w == thing or str(w).rsplit(".", 1)[0] == stem):
                return True
        return False

    def what_im_curious(self, top=10):
        """지금 가장 궁금한 것들(자주 만난 모르는 것 순). 호기심 목록."""
        c = getattr(self, "curiosity", {})
        return sorted(c.items(), key=lambda x: -x[1])[:top]

    def chat(self, text):
        """대화: 아는 건 아기가 배운 걸로 답하고, 모르는 건 인터넷을 검색해서
           알려준다. LLM처럼 통째로 아는 척이 아니라 — 알거나/찾아보거나(사람처럼).
           반환: {say, source, mind}. (예전 세상의 정해 둔 대화 갈래는 2026-12-09에 뺌)"""
        return self._computer_chat(text)


    def why(self, thing):
        """'왜?'에 답한다 — 배운 인과에서 원인을 찾아.
           thing(결과)의 원인을 안다면 '~때문에/~면 ~'으로."""
        causes = getattr(self, "causes", {})
        out = []
        # thing이 결과로 등장한 인과 찾기
        for effect, lst in causes.items():
            if thing in effect or effect in thing:
                for cause, how in lst:
                    out.append({"because": cause, "how": how, "effect": effect})
        return out


    def live(self, steps):
        evs = []
        n = 0
        # 부모 자리(올라마)가 닿는지 아직 모르면 첫 걸음 전에 먼저 알아본다 — 모르는 채로 아기가 물으면 그 물음이
        # 비어 있는 자리로 가서 사이트에만 남았음(round135 '아기와 함께'가 가끔 실패한 까닭, 2026-12-14 고침)
        with self.lock:
            self._active_world()
        if self._seat_wants_thought():
            self._seat_think()
        while True:
            with self.lock:
                durable = bool(getattr(self, "_ledger_identity", None))
                while n < steps:
                    try:
                        evs.append(self.live_one())
                        if durable:
                            # Commit each completed experience, not only the batch.
                            self._save_general_durable()
                    except BaseException:
                        if durable:
                            self._durable_failed = True
                        raise
                    n += 1
                    if self._seat_wants_thought():
                        break                    # 부모 자리(올라마)가 생각할 차례 — 잠금을 풀고 생각하게
                wants = self._seat_wants_thought()
                if not wants:
                    self.save()
                    return evs
            self._seat_think()                   # 아기 잠금 밖(올라마에 묻는 동안 사이트·채팅이 안 멈추게) — 걸음마다 한 번까지
            if n >= steps:
                with self.lock:
                    self.save()
                return evs

    def stats(self):
        rate=(self.hits/self.chances*100) if self.chances else None
        avg_mood=(self.mood_sum/self.lived) if self.lived else None
        days=self.lived; years=days/TICKS_PER_YEAR
        st=stage_for_learning(self)   # 나이가 아니라 학습으로 단계 판정
        return {
            "lived":self.lived,"rate":rate,"patterns":len(self.memory),
            "mem_len":self.mem_len,"saved":os.path.exists(MEMORY_FILE),
            "mood":round(self.mood,3),
            "avg_mood":round(avg_mood,3) if avg_mood is not None else None,
            "feeling":self.last_feeling,
            "age_days":days,"age_years":round(years,2),
            "age_label":f"{int(years)}살 {int(days % TICKS_PER_YEAR)}일",
            "stage_id":st["id"],"stage_name":st["name"],"stage_built":st.get("built",True),
            "words_known":self._known_word_count(),
            "development_policy":"experience_coverage",
        }

    # ── 자동 저장 대상: 단순 dict 학습 상태들 ──
    # 새 능력을 만들면 여기에 이름만 추가하면 save/load가 자동 처리.
    # (손으로 나열하다 자꾸 빼먹던 문제를 근본 해결)
    _SIMPLE_STATE = [
        "sensory_contexts", "reported_sensory_contexts", "sensory_word_experiences", "media_reference_keys", "action_effects", "word_current", "word_history", "curiosity",
        "relations", "isa", "causes", "doubts", "concept_web",
        "grounding", "metaphors", "talk_topics", "partner_said", "first_words",
        "goal_log", "indirect_knowledge", "language_state", "open_questions", "open_problems", "solved_problems", "concept_state", "hypothesis_state", "imitation_state", "hand_state", "private_state", "recall_state", "sleep_state", "surprise_state", "lp_state", "frame_shapes", "emotion_state", "social_state", "map_state", "milestone_state", "plan_state", "chunk_state", "know_state", "run_state", "pending_utterance", "computer_log_total", "read_pages", "heard_answers", "current_goal", "goal_history", "computer_log", "computer_env_state", "outside_state", "teaching_events", "unlabeled_observations", "pending_sensory_forecast", "pending_attention_forecasts", "pending_cross_forecast", "passive_prediction", "labeled_observations", "observed_event_ids", "observed_event_fingerprints", "label_corrections", "reobservation_requests",
        "cross_sit_state", "said_units", "own_said_max", "own_units",
    ]

    def _memory_snapshot(self, checkpoint=None):
        def sig2s(t): return "~".join(t)        # 가변 길이 신호 → 문자열
        mem={}
        for key,nx in list(self.memory.items()):
            ks="|".join(sig2s(t) for t in key)
            mem[ks]={sig2s(t):c for t,c in list(nx.items())}
        data={"mem_len":self.mem_len,"hits":self.hits,"chances":self.chances,
              "lived":self.lived,"mood":self.mood,"mood_sum":self.mood_sum,
              "hist_tail":self.hist[-self.mem_len:] if self.hist else [],
              "explored":sorted(self.explored),
              "episodes":list(self.episodes),
              "world_state":self._world_snapshot(),
              "memory":mem,
              "last_signal":list(self.last_signal) if self.last_signal is not None else None,
              "last_action":self.last_action,
              "word_link":{o:{l:dict(w) for l,w in langs.items()} for o,langs in list(self.word_link.items())},
              "obj_attr":{o:dict(a) for o,a in list(self.obj_attr.items())}}
        # Keep ledger path as an explicit setting, never overwrite external DB on save.
        data["event_ledger_path"] = self._event_ledger_path
        data["ledger_identity"] = getattr(self, "_ledger_identity", None)
        (data["event_ledger_checkpoint_count"],
         data["event_ledger_checkpoint_digest"]) = (self._ledger_checkpoint_snapshot() if checkpoint is None else checkpoint)
        # 자동 저장: 등록된 단순 상태들(빼먹지 않게)
        env = getattr(self, "_env", None)
        if env is not None:
            self.computer_env_state = {"kind": getattr(env.source, "kind", None), "state": env.snapshot()}
            home = getattr(self, "_home_env", None)
            if home is not None:
                self.computer_env_state["home"] = home.snapshot()     # 나가 있어도 집은 그대로(⑦)
        if getattr(self, "_concept_mem", None) is not None:
            self.concept_state = self._concept_mem.snapshot()
            self.concept_state["pages_since"] = getattr(self, "_concept_pages", 0)
        if getattr(self, "_hypo_book", None) is not None:
            self.hypothesis_state = self._hypo_book.snapshot()
        if getattr(self, "_imit", None) is not None:
            self.imitation_state = self._imit.snapshot()
        if getattr(self, "_recall_mem", None) is not None:
            self.recall_state = self._recall_mem.snapshot()
        if getattr(self, "_lp_mem", None) is not None:
            self.lp_state = self._lp_mem.snapshot()
        lang = getattr(self, "_lang", None)
        if lang is not None:
            self.language_state = {"morph": lang[0].snapshot(), "frames": lang[1].snapshot(),
                                   "speech": self._speech.snapshot(), "semantic": self._semantic.snapshot(),
                                   "semantic_seen": getattr(self, "_semantic_seen", None)}
        for name in self._SIMPLE_STATE:
            v = getattr(self, name, {})
            data[name] = dict(v) if isinstance(v, dict) else v
        # 자가진단: dict인데 저장 목록에 없는 '학습스러운' 속성 경고
        self._warn_unsaved(data)
        return data

    def save(self):
        self._require_valid_learning_state()
        if getattr(self, "_long", None) is not None:
            self._long[0].commit()       # 장부를 먼저 확정한 뒤 저장 파일을 쓴다
        data = (self._save_general_durable() if getattr(self, "_ledger_identity", None)
                else self._memory_snapshot())
        # Atomic replacement prevents interrupted writes from truncating long-term memory.
        import tempfile
        directory = os.path.dirname(os.path.abspath(MEMORY_FILE))
        fd, temp_path = tempfile.mkstemp(prefix=".baby-memory-", suffix=".tmp", dir=directory)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp_path, MEMORY_FILE)
            # A durable file fsync alone does not guarantee the directory entry
            # survives a power failure on POSIX filesystems. Flush the rename.
            if os.name == "posix":
                flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
                dir_fd = os.open(directory, flags)
                try:
                    os.fsync(dir_fd)
                finally:
                    os.close(dir_fd)
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)
        self._vault_after_save()

    def _vault_after_save(self):
        """기억 잠금: 저장할 때마다 지문을 적고, 10분이 지났으면 새 판으로 잠근다(이전 판 2개 남김)."""
        try:
            import memory_vault as mv
        except ImportError:
            return
        try:
            mv.write_sidecar(MEMORY_FILE)
            import time as _t
            last = getattr(self, "_last_seal", None)
            if last is None:
                made = [m.get("made", 0) for _, m in mv.seals(MEMORY_FILE) if m]
                last = max(made) if made else 0.0
            if _t.time() - last < mv.SEAL_INTERVAL:
                self._last_seal = last
                self._vault_backup(mv)
                return
            lm = getattr(self, "_long", None)
            r = mv.seal(MEMORY_FILE, long_memory_path(), ledger_conn=lm[0].conn if lm else None)
            self._last_seal = _t.time()
            if r.get("past_unchanged") is False:
                print("⚠ 기억 잠금: 예전 기억(장부 앞부분)이 이전 판과 달라요 — 이전 판을 지우지 않고 남겨 둠:", r["folder"])
                self._clog("⚠ 예전 기억이 이전 잠금판과 다름(이전 판 보관)")
            else:
                self._clog(f"🔒 기억 잠금: 새 판({r['rows']['count'] if r.get('rows') else 0}개 기억), 지운 옛 판 {len(r['removed'])}개")
            self._vault_backup(mv, force=True)
        except Exception as e:
            print("기억 잠금 실패:", type(e).__name__, e)

    @staticmethod
    def _backup_folders():
        try:
            import config
            return list(getattr(config, "BACKUP_FOLDERS", []) or [])
        except Exception:
            return []

    def _vault_backup(self, mv, force=False):
        """USB·외장 하드에 'AGI아기_백업' 폴더가 있으면 최신 잠금판을 복사한다(1분에 한 번 살핌)."""
        import time as _t
        if not force and _t.time() - getattr(self, "_last_backup_scan", 0.0) < mv.BACKUP_SCAN_SECONDS:
            return
        self._last_backup_scan = _t.time()
        targets = mv.backup_targets(self._backup_folders())
        if not targets:
            return
        r = mv.backup(MEMORY_FILE, targets)
        for dst in r.get("copied", []):
            msg = f"💾 기억 사본을 PC 밖에 복사함: {dst} — 다 됐으니 USB·외장 하드는 뽑아 두세요(꽂혀 있으면 랜섬웨어가 같이 암호화할 수 있음)"
            print(msg); self._clog(msg)
        for t, why in r.get("failed", []):
            print("기억 사본 복사 실패:", t, why)
        self._last_backup_report = r

    def _world_snapshot(self):
        w = self.world
        # (예전 세상의 자리·주의·닿음·소리·지연 보상 칸은 2026-12-09에 그 세상과 함께 뺌. 예전 기억 파일의 그 칸은 불러올 때 안 씀)
        return {
            "objects": w.objects, "obj_attr": w.obj_attr,
            "active_langs": list(w.active_langs),
        }

    def _restore_world(self, state):
        if not isinstance(state, dict):
            return
        w = self.world
        # (예전 기억 파일의 사물 그림·소리 칸 vision_cache·sightings·audio_cache 등은 2026-12-15에 그 기능과 함께 뺌 — 불러올 때 안 씀)
        for key in ("objects", "obj_attr"):
            value = state.get(key)
            if isinstance(value, dict):
                getattr(w, key).update(value)
        if isinstance(state.get("active_langs"), list):
            w.active_langs = list(state["active_langs"])

    def _warn_unsaved(self, data):
        """저장 안 된 학습 상태가 있으면 알려준다(까먹음 방지 안전장치)."""
        known = set(data.keys()) | {
            "memory","world","rng",
            "explored","hist","last_signal","episodes",
        }
        for attr, val in list(self.__dict__.items()):
            if attr in known or attr.startswith("_"):
                continue
            # dict인데 내용이 있고 저장 안 됨 = 까먹을 위험
            if isinstance(val, dict) and len(val) > 0:
                print(f"[저장경고] '{attr}' 가 저장 목록에 없음 — _SIMPLE_STATE 에 추가 권장")

    def _validate_event_ledger_snapshot(self, snapshot):
        """Validate external replay ledger before mutating any learning state.

        A mismatch must not partially restore memory or silently migrate IDs.
        This detects divergence; it cannot recover an interrupted transition.
        """
        path = snapshot.get("event_ledger_path")
        if not path:
            return
        if not isinstance(path, str) or not os.path.isfile(path):
            raise FileNotFoundError("event ledger missing: " + str(path))
        # Read through a temporary independent connection, without changing
        # the active ledger path or touching in-memory learning structures.
        with sqlite3.connect(__import__("pathlib").Path(path).as_uri() + "?mode=ro", uri=True, timeout=30) as conn:
            # Pin the count and digest to one database generation. Without an
            # explicit read transaction, concurrent inserts can produce a count
            # from generation N and a digest from generation N+1.
            conn.execute("BEGIN")
            schema = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='events'").fetchone()
            if schema is None:
                raise RuntimeError("event ledger schema missing: " + path)
            self._check_ledger_identity(conn, snapshot.get("ledger_identity"))
            checkpoint = snapshot.get("event_ledger_checkpoint_count")
            if checkpoint is not None:
                actual_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
                if type(checkpoint) is not int or checkpoint != actual_count:
                    raise RuntimeError("event ledger / learning snapshot mismatch: event count differs")
            expected = snapshot.get("event_ledger_checkpoint_digest")
            if expected is not None:
                digest = hashlib.sha256()
                for event_id, fingerprint in conn.execute(
                        "SELECT event_id, fingerprint FROM events ORDER BY event_id"):
                    for field in (event_id, fingerprint):
                        payload = ("" if field is None else field).encode("utf-8")
                        digest.update(len(payload).to_bytes(8, "big"))
                        digest.update(payload)
                        digest.update(b"\x01" if field is None else b"\x00")
                if not isinstance(expected, str) or digest.hexdigest() != expected:
                    raise RuntimeError("event ledger / learning snapshot mismatch: event content digest differs")

    def load(self):
        if not os.path.exists(MEMORY_FILE): return False
        with open(MEMORY_FILE,encoding="utf-8") as f: d=json.load(f)
        return self._load_memory_snapshot(d)

    def load_recovering(self):
        """Startup recovery for a JSON memory paired with a durable event ledger.

        A current JSON snapshot may contain newer non-sensor learning, so never
        replace it with an older SQLite snapshot merely because one exists.
        Recover a stale JSON only when its checkpoint is a verified insertion
        prefix of the committed ledger. Keep the JSON untouched until save().
        """
        from pathlib import Path
        try:
            # 기억 잠금: 켤 때 기억이 망가졌으면(암호화·바뀜·없어짐) 멀쩡한 최신 잠금판으로 되돌린다
            import memory_vault as mv
            r = mv.check(MEMORY_FILE, long_memory_path(), backups=mv.backup_targets(self._backup_folders()))
            self._vault_check = r
            if r.get("restored"):
                print(f"⚠ 기억이 망가져서({r['why']}) 잠근 판 {r['restored']}으로 되돌렸어요. 망가진 파일은 옆에 둠: {r['moved']}")
            elif not r.get("ok"):
                print("⚠ 기억 확인:", r.get("why"))
        except ImportError:
            pass
        default_ledger = Path(MEMORY_FILE).resolve().with_suffix('.events.sqlite3')
        if not os.path.exists(MEMORY_FILE):
            if not default_ledger.exists():
                return False
            # Only the canonical sibling is eligible for implicit recovery.
            # Never start a blank learner over a damaged or unrelated ledger.
            with sqlite3.connect(default_ledger.as_uri() + "?mode=ro", uri=True) as conn:
                row = conn.execute("SELECT payload FROM learning_snapshot WHERE id=1").fetchone()
                if row is None:
                    raise RuntimeError("canonical ledger has no committed memory")
                snapshot = json.loads(row[0])
                identity = snapshot.get("ledger_identity")
                if not isinstance(identity, str) or not identity:
                    raise RuntimeError("canonical ledger has no identity")
                self._check_ledger_identity(conn, identity)
            if not self.load_durable_observation(default_ledger):
                raise RuntimeError("canonical ledger recovery failed")
            self._startup_recovered = True
            return True
        raw = Path(MEMORY_FILE).read_bytes()
        data = json.loads(raw)
        path = data.get("event_ledger_path")
        if not path:
            if default_ledger.exists():
                from contextlib import closing
                with closing(sqlite3.connect(default_ledger.as_uri() + "?mode=ro", uri=True)) as conn:
                    conn.execute("BEGIN")
                    table = conn.execute("SELECT 1 FROM sqlite_master WHERE name='initialization_origin' AND type='table'").fetchone()
                    origin = conn.execute("SELECT digest, snapshot_digest FROM initialization_origin").fetchall() if table else []
                    row = conn.execute("SELECT payload FROM learning_snapshot WHERE id=1").fetchone() if origin else None
                    if not row or origin != [(hashlib.sha256(raw).hexdigest(), hashlib.sha256(row[0].encode("utf-8")).hexdigest())]:
                        raise RuntimeError("unlinked canonical ledger exists; explicit recovery required before learning")
                    snapshot = json.loads(row[0])
                    identity = snapshot.get("ledger_identity")
                    if not identity or snapshot.get("event_ledger_path") != str(default_ledger):
                        raise RuntimeError("invalid initialization identity or path")
                    self._check_ledger_identity(conn, identity)
                result = self._load_memory_snapshot(snapshot)
                self._durable_snapshot_token = hashlib.sha256(row[0].encode("utf-8")).hexdigest()
                self._startup_recovered = True
                return result
            return self._load_memory_snapshot(data)
        from pathlib import Path
        from contextlib import closing
        with closing(sqlite3.connect(Path(path).as_uri() + "?mode=ro", uri=True, timeout=30)) as conn:
            conn.execute("BEGIN")
            if not data.get("ledger_identity") and conn.execute("SELECT 1 FROM sqlite_master WHERE name='migration_origin'").fetchone():
                origin = conn.execute("SELECT digest, snapshot_digest FROM migration_origin").fetchall()
                migrated = conn.execute("SELECT payload FROM learning_snapshot WHERE id=1").fetchone()
                if not migrated or origin != [(hashlib.sha256(raw).hexdigest(), hashlib.sha256(migrated[0].encode("utf-8")).hexdigest())]:
                    raise RuntimeError("legacy migration origin mismatch")
                upgraded = json.loads(migrated[0])
                if upgraded.get("event_ledger_path") != path or not upgraded.get("ledger_identity"):
                    raise RuntimeError("invalid migrated snapshot")
                self._check_ledger_identity(conn, upgraded["ledger_identity"])
                result = self._load_memory_snapshot(upgraded)
                self._durable_snapshot_token = hashlib.sha256(migrated[0].encode("utf-8")).hexdigest()
                self._startup_recovered = True
                return result
            self._check_ledger_identity(conn, data.get("ledger_identity"))
            table = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='learning_snapshot'").fetchone()
            row = conn.execute("SELECT payload FROM learning_snapshot WHERE id=1").fetchone() if table else None
            current = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            old = data.get("event_ledger_checkpoint_count")
            ancestry = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='snapshot_ancestry'").fetchone()
            known_ancestor = (row is not None and ancestry and data.get("ledger_identity") and
                              conn.execute("SELECT 1 FROM snapshot_ancestry WHERE digest=?", (self._snapshot_digest(raw),)).fetchone())
            if known_ancestor and self._snapshot_digest(raw) != self._snapshot_digest(row[0]):
                committed = json.loads(row[0])
                if committed.get("ledger_identity") != data.get("ledger_identity") or committed.get("event_ledger_path") != path:
                    raise RuntimeError("durable recovery snapshot identity mismatch")
                data = committed
                recovered = True
            elif row is not None and type(old) is int and 0 <= old < current:
                # Prove that the older JSON belongs to this ledger, rather than
                # accepting an unrelated database with a larger event count.
                digest = hashlib.sha256()
                for eid, fp in conn.execute("SELECT event_id, fingerprint FROM (SELECT event_id, fingerprint FROM events ORDER BY rowid LIMIT ?) ORDER BY event_id", (old,)):
                    for field in (eid, fp):
                        payload = ("" if field is None else field).encode("utf-8")
                        digest.update(len(payload).to_bytes(8, "big"))
                        digest.update(payload)
                        digest.update(b"\x01" if field is None else b"\x00")
                if digest.hexdigest() != data.get("event_ledger_checkpoint_digest"):
                    raise RuntimeError("cannot prove stale JSON ledger ancestry")
                committed = json.loads(row[0])
                if committed.get("ledger_identity") != data.get("ledger_identity") or committed.get("event_ledger_path") != path or committed.get("event_ledger_checkpoint_count") != current:
                    raise RuntimeError("durable recovery snapshot does not match ledger")
                data = committed
                recovered = True
            else:
                recovered = False
        # Existing validation checks the complete ledger digest before mutation.
        if row is not None:
            committed = json.loads(row[0])
            if (committed.get("ledger_identity") != data.get("ledger_identity") or committed.get("event_ledger_path") != path or
                committed.get("event_ledger_checkpoint_count") != data.get("event_ledger_checkpoint_count") or
                committed.get("event_ledger_checkpoint_digest") != data.get("event_ledger_checkpoint_digest")):
                # Ordinary event writers may have advanced the ledger; do not
                # authorize a durable writer against an inconsistent snapshot.
                raise RuntimeError("durable snapshot / JSON checkpoint mismatch")
        result = self._load_memory_snapshot(data)
        if row is not None:
            self._durable_snapshot_token = hashlib.sha256(row[0].encode("utf-8")).hexdigest()
        self._startup_recovered = recovered
        return result

    def _load_memory_snapshot(self, d):
        self._validate_event_ledger_snapshot(d)
        self.mem_len=d.get("mem_len",self.mem_len)
        self.hits=d.get("hits",0); self.chances=d.get("chances",0)
        self.lived=d.get("lived",0)
        self.mood=d.get("mood",0.0); self.mood_sum=d.get("mood_sum",0.0)
        self.hist=[tuple(x) for x in d.get("hist_tail",[])]
        self.explored=set(d.get("explored",[]))
        self._close_long_memory()
        self._legacy_episodes = list(d.get("episodes", []))   # 옛 기억(장부 없던 때) 옮기기용
        self.episodes=deque(self._legacy_episodes[-RECENT_EPISODES:], maxlen=RECENT_EPISODES)
        self._restore_world(d.get("world_state", {}))
        ls=d.get("last_signal"); self.last_signal=tuple(ls) if ls is not None else None
        self.last_action=d.get("last_action")
        self.word_link=defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
        for o,langs in d.get("word_link",{}).items():
            for l,w in langs.items():
                for wd,c in w.items(): self.word_link[o][l][wd]=c
        def s2sig(s): return tuple(s.split("~"))
        self.memory=defaultdict(lambda:defaultdict(int))
        for ks,nx in d.get("memory",{}).items():
            key=tuple(s2sig(p) for p in ks.split("|"))
            for ns,c in nx.items():
                self.memory[key][s2sig(ns)]=c
        self.word_current=d.get("word_current",{})
        self.word_history=d.get("word_history",{})
        self.curiosity=d.get("curiosity",{})
        self.relations=d.get("relations",{})
        self.isa=d.get("isa",{})
        # 자동 복원: 등록된 단순 상태들(빼먹지 않게)
        for name in self._SIMPLE_STATE:
            setattr(self, name, d.get(name, {}))
        # 목록형 상태는 목록으로 (옛 저장 호환)
        for _nm in ("sensory_word_experiences","talk_topics","first_words","teaching_events","unlabeled_observations","labeled_observations","observed_event_ids","goal_history","computer_log"):
            if not isinstance(getattr(self,_nm,None), list): setattr(self,_nm,[])
        self._env = None    # 컴퓨터 세상은 저장된 상태(computer_env_state)로 다음 걸음에 다시 만든다
        self._home_env = None   # 나가 있을 때 저장했으면 집은 computer_env_state["home"]에서 다시 만든다(⑦)
        self._lang = None   # 말 배운 것은 language_state에서 다시 만든다
        self._concept_mem = None
        self._hypo_book = None
        self._imit = None
        self._recall_mem = None
        self._lp_mem = None
        self._speech = None
        self._semantic = None
        ledger_path = d.get("event_ledger_path")
        self._ledger_identity = d.get("ledger_identity")
        if ledger_path:
            self._event_ledger_path = ledger_path
        # Older memories predate the durable replay ledger: recover retained IDs.
        self.observed_event_ids = list(dict.fromkeys(
            [v for v in self.observed_event_ids if isinstance(v, str) and v]
            + [e.get("event_id") for e in self.labeled_observations
               if isinstance(e, dict) and isinstance(e.get("event_id"), str) and e.get("event_id")]))
        if not isinstance(self.observed_event_fingerprints, dict):
            self.observed_event_fingerprints = {}
        self.observed_event_fingerprints = {
            k: v for k, v in self.observed_event_fingerprints.items()
            if isinstance(k, str) and isinstance(v, str) and len(v) == 64
            and all(ch in "0123456789abcdef" for ch in v)
        }
        # Migration: reconstruct fingerprints only for observations still present.
        # Older evicted records remain deduplicated but cannot be content-verified.
        for e in self.labeled_observations:
            if not isinstance(e, dict) or not isinstance(e.get("event_id"), str):
                continue
            try:
                fp = self._observation_fingerprint(e["features"], e["object"], e["word"],
                                                   e["lang"], e["modality"], e["reported_source"])
                self.observed_event_fingerprints.setdefault(e["event_id"], fp)
            except (KeyError, TypeError, AttributeError):
                pass
        if self._event_ledger_path is not None:
            # Persist any legacy JSON-only IDs before dropping the RAM index.
            self.enable_disk_event_ledger(self._event_ledger_path)
        for _nm in ("grounding","metaphors","partner_said","reobservation_requests"):
            if not isinstance(getattr(self,_nm,None), dict): setattr(self,_nm,{})
        self.obj_attr=defaultdict(lambda: defaultdict(int))
        for o,a in d.get("obj_attr",{}).items():
            for k,c in a.items(): self.obj_attr[o][k]=c
        self.words_known = self._count_known()
        return True


MIN_LOOPS_DEFAULT=10000
class AutoGrow:
    def __init__(self, get_baby):
        self.get_baby=get_baby; self.running=False; self.rate=200
        self.loops=0; self.min_loops=MIN_LOOPS_DEFAULT; self.target_years=None; self._t=None
        self.curious_auto=True     # 살아가며 스스로 호기심 탐험할지
        self.curious_every=3        # 몇 루프마다 탐험/로그할지(자주 보이게)
        self.activity=[]            # 최근 한 일(화면에 실시간 표시)
    def _log(self, msg):
        self.activity.append(msg)
        self.activity = self.activity[-30:]   # 최근 30개만
    def _status_line(self, b, curious_now, search_on):
        """지금 상태 한 줄 — 살아있는 동안 계속 나오는 실황."""
        goal = (getattr(b, "current_goal", None) or {}).get("word")
        names = ", ".join(c[0] for c in curious_now[:3]) or "없음"
        return (f"💻 사는 중 — {b.lived}걸음, 읽은 페이지 {len(getattr(b, 'read_pages', {}))}개, "
                f"궁금: {names}" + (f", 찾는 중: '{goal}'" if goal else ""))

    def _loop(self, mygen=0):
        err_run = 0
        CHUNK = 100   # 잘게 살면서 사이사이 실황을 뱉는다 — 기계가 느려도 로그가 안 끊긴다
        while self.running and getattr(self, "_gen", mygen) == mygen:
            try:
                b=self.get_baby()
                # ① 살기: 한 덩어리를 잘게 쪼개고, 3초마다 무조건 실황 한 줄
                done=0; total=max(1,self.rate)
                while done < total and self.running and getattr(self,"_gen",mygen)==mygen:
                    step=min(CHUNK, total-done)
                    b.live(step)          # live가 스스로 잠깐 락을 잡음 — 말 걸기와 교대 가능
                    done+=step
                    # 컴퓨터 세상에서 한 일(읽음·물어봄·부탁·찾음)을 그대로 보여준다
                    with b.lock:
                        _cl = list(getattr(b, "computer_log", []))
                        _total = getattr(b, "computer_log_total", len(_cl))
                        _total = _total if isinstance(_total, int) else len(_cl)
                    _seen = getattr(self, "_clog_seen", None)
                    if _seen is None or _seen > _total:
                        _seen = max(0, _total - 5)
                    _new = min(len(_cl), _total - _seen)
                    for _line in (_cl[-_new:] if _new else [])[-10:]:
                        self._log(_line)
                    self._clog_seen = _total
                    if time.time()-getattr(self,"_beat",0.0) >= 3.0:
                        with b.lock:
                            curious_now = b.what_im_curious(5) if hasattr(b,"what_im_curious") else []
                            line = self._status_line(b, curious_now, SETTINGS.get('real_search'))
                        self._log(line)
                        self._beat=time.time()
                if not (self.running and getattr(self,"_gen",mygen)==mygen):
                    break
                self.loops+=1
                err_run = 0
            except Exception as e:
                # 자동이 소리 없이 죽지 않는다 — 무슨 일인지 화면 로그에 보인다
                err_run += 1
                self._log(f"💥 자동이 문제를 만남: {type(e).__name__}: {str(e)[:90]}")
                try:
                    import traceback; traceback.print_exc()
                except Exception:
                    pass
                if err_run >= 3:
                    self._log("⏸ 같은 문제가 반복돼 자동을 멈춥니다 — 위 💥 내용을 그대로 알려주세요")
                    self.running=False
                    break
                time.sleep(1.0)
                continue
            if self.target_years is not None:
                if self.get_baby().lived/TICKS_PER_YEAR>=self.target_years and self.loops>=self.min_loops:
                    self.running=False; break
            time.sleep(0.5)
    def start(self,rate=None,min_loops=None,target_years=None,curious_auto=None):
        if rate:self.rate=rate
        if min_loops is not None:self.min_loops=max(1,int(min_loops))
        if curious_auto is not None:self.curious_auto=bool(curious_auto)
        self.target_years=target_years
        if self.running:return
        # 켤 때마다 새로 — 껐다 켜도 실황이 바로 나온다(루프번호·박동시계 리셋).
        # 세대 표식: 빨리 껐다 켜도 옛 스레드는 자기 세대가 끝난 걸 보고 즉시 죽는다(두 개 안 돎).
        self._gen = getattr(self, "_gen", 0) + 1
        self.loops = 0
        self._beat = 0.0
        self._log("▶ 자동 성장 시작 — 알아서 살고 배웁니다")
        self._log("🍼 깨어났어요 — 몇 초 안에 실황이 떠요")
        self.running=True
        self._t=threading.Thread(target=self._loop, args=(self._gen,), name=f"autogrow-{self._gen}", daemon=True)
        self._t.start()
    def stop(self):
        self.running=False; self._log("⏸ 멈춤")
    def status(self):
        return {"running":self.running,"rate":self.rate,"loops":self.loops,
                "min_loops":self.min_loops,"target_years":self.target_years,
                "curious_auto":self.curious_auto,
                "activity":list(reversed(self.activity))}   # 최신이 위로

def _make(mem_len=2, restore=True):
    b=Baby(mem_len=mem_len)
    if restore:
        b.load_recovering()
    for lg in ('en','ja'):
        b.world.enable_lang(lg)
    # 사전에서 초급 명사를 환경에 채운다(유아기엔 적게 시작).
    # 처음 1회는 사전 XML을 받느라 시간이 걸린다(dict_cache에 저장 후 빨라짐).
    try:
        # 모국어(한국어) + 외국어(영어) 기초 단어를 같이 로드 — 처음부터 다국어.
        load_dictionary_into(b.world, levels=('초급',), pos=('명사','동사'), limit=2000, lang='ko')
        load_dictionary_into(b.world, pos=('명사','동사'), limit=600, lang='en')
        # 일본어 기초 단어(JLPT N5·N4) — 명사·동사. 어순은 명사→동사(한국어와 같음).
        load_dictionary_into(b.world, pos=('명사','동사'), limit=400, lang='ja')
        # 번역 연결: 한 사물에 여러 언어 달기(사과=apple=リンゴ).
        # 샘플 단어로 시작. 네 컴퓨터(USE_REAL_TRANSLATION=True)에선 더 많이 가능.
        link_translations_into(b.world, list(_SAMPLE_TRANSLATIONS.keys()))
        # (백지 원칙) 태어날 때는 아무 단어도 미리 가르치지 않는다.
        #  세상엔 사물이 '존재'하지만(world.objects), 아기는 겪어서(보고+이름 듣고
        #  여러 번 반복해서) 스스로 알아간다. 번역 연결(사과=apple)도 아기가
        #  둘 다 겪은 뒤에 잇는다 — 미리 주입하지 않는다.
    except Exception as e:
        print('사전 로드 건너뜀(나중에 가능):', e)
    # 진단: 사물이 몇 개 로드됐나. 0이면 사전 다운로드가 안 된 것.
    _n = len(b.world.objects)
    if _n == 0:
        print('=' * 50)
        print('[경고] 사물(단어)이 0개입니다. 사전을 못 받았습니다.')
        print('  인터넷 연결을 확인하세요. 사전은 github에서 받습니다.')
        print('  (회사망/방화벽이 github를 막으면 실패할 수 있습니다.)')
        print('  사물이 0개면 살게하기/문장 버튼이 작동하지 않습니다.')
        print('=' * 50)
    else:
        print(f'[준비됨] 사물 {_n}개 로드. 이제 살게하기를 눌러도 됩니다.')
    return b
_current={"baby":_make()}
def get_baby():return _current["baby"]
def reset_baby(mem_len=2):
    # Explicit reset discards the current learning state, but rebuilds the same
    # dictionary-backed environment as first startup (not an empty World).
    # A reset must not silently resurrect a canonical durable memory on restart.
    from pathlib import Path
    if Path(MEMORY_FILE).resolve().with_suffix('.events.sqlite3').exists() or getattr(get_baby(), '_event_ledger_path', None):
        raise RuntimeError("durable memory reset requires explicit archival of the ledger and JSON")
    if os.path.exists(MEMORY_FILE):
        os.remove(MEMORY_FILE)
    old = _current.get("baby")
    if old is not None:
        old._close_long_memory()
    lp = long_memory_path()
    for suffix in ("", "-wal", "-shm"):
        if os.path.exists(lp + suffix):
            os.remove(lp + suffix)       # 사용자가 직접 '처음부터'를 누른 경우만 지운다
    _current["baby"] = _make(mem_len=mem_len, restore=False)
    return _current["baby"]
auto=AutoGrow(get_baby)
# 자동 성장은 사용자가 '자동 성장 시작' 버튼을 눌러야 시작된다.
# (서버 켰다고 멋대로 돌지 않는다.)
# (baby.py를 바로 실행하면 예전 세상의 숨은 보상 성공률을 재던 부분은 2026-12-09에 뺌. 켜기는 server.py로)
