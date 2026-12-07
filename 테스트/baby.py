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
# 실시간으로 계속 소리내기. 지금은 학습기간이라 꺼둠.
# 나중에 시간 배율을 인간 속도로 맞추면 True로 켜서 사람처럼 실시간 발성.
USE_REALTIME_SPEECH = False
# 번역을 kaikki에서 실시간으로 받을지(네 컴퓨터=True), 샘플로 검증할지(False).
USE_REAL_TRANSLATION = False

# 화면 버튼으로 런타임에 켜고 끄는 설정. (사이트에서 자동 다운로드 ON/OFF)
SETTINGS = {
    'real_image': USE_REAL_IMAGE,
    'real_sound': USE_REAL_SOUND,
    'real_translation': USE_REAL_TRANSLATION,
    # 아기가 사는 세상: 'computer' = 몸 없는 컴퓨터(화면·링크·검색·사람),
    #                  'legacy'   = 예전 빛·소리·접촉 세상
    'world': 'computer',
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

def set_setting(key, value):
    """화면 버튼이 부르는 함수. 설정을 켜고/끄고, 관련 캐시를 비워 새로 받게 한다."""
    if key not in SETTINGS:
        return False
    if key == 'world':
        if isinstance(value, bool):          # 화면 버튼은 켜기/끄기로 보낸다
            value = 'computer' if value else 'legacy'
        if value not in ('computer', 'legacy'):
            return False
        SETTINGS[key] = value
        apply_world_mode(value)
    else:
        SETTINGS[key] = bool(value)
    b = _current.get('baby')
    if b is not None and key in ('world', 'internet', 'screen'):
        b._env = None              # 다음 걸음에 새 세상으로 다시 만든다
        b.last_signal = None
    if b is not None:
        # 켜면 다음에 새 특징을 받아오도록 캐시를 비운다
        if key == 'real_image':
            b.world.vision_cache.clear()
        elif key == 'real_sound':
            b.world.audio_cache.clear()
    return True

MEMORY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "baby_memory.json")
def long_memory_path():
    """평생 기억 장부(SQLite). 저장 파일 옆에 둔다."""
    return os.path.splitext(MEMORY_FILE)[0] + ".experiences.sqlite3"

# ── 나이 환산 (네가 정한 것) ──
#  1틱 = AGI가 인간 "1일"치를 배우는 양.  AGI 1살 = 365틱.
#  현실 1일 = AGI 10살치 성장.
TICKS_PER_YEAR = 365

STAGES = [
    {"id":0,"from":0.0,"name":"신생아 · 패턴 쌓기","built":True},
    {"id":1,"from":1.0,"name":"기분이 생김","built":True},
    {"id":2,"from":2.0,"name":"행동을 스스로 고르기 (진짜 학습)","built":True},
    {"id":3,"from":4.0,"name":"기억을 길게 잇기 · 지연 인과","built":True},
    {"id":4,"from":6.0,"name":"단어를 배우고 말함 (소리-경험 연결)","built":True},
    {"id":5,"from":8.0,"name":"두 단어를 이어 짧은 문장 (어순)","built":True},
]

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
    """단계를 '나이'가 아니라 '학습한 내용'으로 정한다.
       살수록 자동으로 오르는 게 아니라, 진짜 배워야 다음 단계로."""
    if SETTINGS.get("world") == "computer" and hasattr(baby, "_growth_stage"):
        return baby._growth_stage()
    words = len(getattr(baby, "word_link", {}))
    grammar = sum(getattr(baby, "syntax3", {}).get("ko", {}).values()) if hasattr(baby, "syntax3") else 0
    rels = len(getattr(baby, "relations", {}))
    isa = len(getattr(baby, "isa", {}))
    causes = len(getattr(baby, "causes", {}))
    # 위에서부터: 많이 배운 단계일수록 먼저 검사
    if isa >= 3 or causes >= 2:
        return {"id":4, "name":"추론 · 생각하기"}        # 분류·인과를 안다
    if rels >= 2:
        return {"id":3, "name":"호기심 · 스스로 배우기"}   # 찾아 배운 게 있다
    if words >= 300 and grammar >= 100:
        return {"id":2, "name":"말하기 · 단어와 문장"}     # 단어·문법을 익혔다
    if words >= 50:
        return {"id":1, "name":"말 트임 · 단어 익히는 중"} # 단어를 배우는 중
    return {"id":0, "name":"유아기 · 보고 듣기"}          # 막 시작

# ── 세상 ──
#  밝기/소리 신호 + 숨은 보상 규칙.
#  '상황'은 (직전 신호들)이고, 상황마다 좋은 행동이 정해져 있다(아기는 모름).
#  행동은 여러 개. 아기는 겪으며 "이 상황엔 이 행동" 을 스스로 배운다.
LIGHT=["dark","dim","bright"]; SOUND=["quiet","soft","loud"]
ACTIONS=["gaze","reach","still","cry"]   # 본다 / 뻗는다 / 가만히 / 운다
LEGACY_ACTIONS=list(ACTIONS)
IMAGINE_TOP=3   # 컴퓨터 세상에서 행동 하나당 떠올리는 결과 수
PROSPECT_MASS=0.9   # 컴퓨터 세상: '해 보면 새로울까'를 볼 때 떠올리는 결과(가능성 합이 이만큼 될 때까지)
REACH_PROB=0.8   # 컴퓨터 세상: 부탁받은 게 화면에 보이면 누르는 끌림(나머지는 평소처럼 고름)
# 끈질긴 궁금증(사용자 요청): 못 풀면 잊지 않고 남겼다가, 시간이 지나면 안 해 본 방법으로 다시 해 본다
SELF_GOAL_CURIOSITY=5   # 이만큼 자꾸 마주친 모르는 것은 스스로 '알아낼 것'으로 정한다
SELF_GOAL_PROB=0.05     # 할 일이 없을 때 한 걸음마다 스스로 목표를 세울 확률
REVISIT_GAP=200         # 못 푼 것은 이만큼 지난 뒤 다시 꺼낸다
REVISIT_PROB=0.05       # 할 일이 없을 때 한 걸음마다 못 푼 것을 다시 꺼낼 확률
TRY_NEW_PROB=0.5        # 다시 할 때 안 해 본(덜 해 본) 방법을 먼저 고를 확률
SELF_PATIENCE=150       # 스스로 정한 목표·다시 해 보기는 이만큼 해 보고 일단 내려놓는다(잊지는 않음)
RECENT_EPISODES=300   # 저장 파일에 같이 두는 최근 경험 수(평생 기억은 장부에 전부)
# 관측 형식 번호. 세상이 바뀌면 번호도 바뀌어 옛 경험과 섞이지 않는다.
OBS_SCHEMA=3
def apply_world_mode(mode):
    """세상 종류에 맞게 행동 목록과 관측 형식을 바꾼다(제자리 변경: 다른 곳 참조 유지)."""
    global OBS_SCHEMA
    if mode == 'computer':
        try:
            import computer_world
        except ImportError as e:
            print("컴퓨터 세상 파일(computer_world.py)이 없어 예전 세상으로 삽니다:", e)
            SETTINGS['world'] = 'legacy'
            ACTIONS[:] = LEGACY_ACTIONS
            OBS_SCHEMA = 3
            return
        ACTIONS[:] = computer_world.ACTIONS
        OBS_SCHEMA = 4
    else:
        ACTIONS[:] = LEGACY_ACTIONS
        OBS_SCHEMA = 3
apply_world_mode(SETTINGS.get('world', 'legacy'))
# 4단계: 옹알이 후보(아직 뜻 없는 소리 조각).
BABBLE=["ba","mu","da","go","ne","pa","ti","lo","wa","ki","bo","na","se","ru","mi"]
# 환경의 사물들: 사물(경험) -> {언어코드: 단어}.
# 모국어는 한국어(ko). 같은 사물에 외국어를 추가로 얹을 수 있다(ko는 유지).
# 하드코딩 정답표가 아니라 "환경이 들려주는 소리"일 뿐 — 들으며 스스로 연결.
OBJECTS={}   # 비움 — 내가 멋대로 박은 단어 제거. 사전(dict_loader)에서 채운다.
# 5단계: 두 단어 문장. 한국어 어순 (대상)(행동). 사물에 어울리는 행동을 환경이 들려준다(아기는 모른 채 어순을 배운다).
# 5단계 다국어 문장. (의미) -> 언어 -> (대상단어, 행동단어).
# 어순은 언어마다 다르다: 한국어/일본어는 대상→행동, 영어는 행동→대상.
# 문장 어순 규칙(언어별). 단어는 사전에서 온다 — 여기에 단어를 박지 않는다.
# thing_first: 명사(대상)->동사(행동)  /  action_first: 동사->명사
SENT_ORDER = {"ko":"thing_first", "ja":"thing_first", "en":"action_first"}


class World:
    """발달형 세상: 아기가 자랄수록(나이) 신호 채널이 늘어 상황이 풍부해진다.
       어릴 땐 단순(밝기만), 크면 소리·촉각·위치가 추가돼 배울 게 계속 생긴다.
       상황마다 좋은 행동이 정해져 있고(아기는 모름), 겪으며 스스로 배운다."""
    def __init__(self, seed=7):
        self.rng=random.Random(seed); self.i=0; self.dir=1
        self.best={}
        self.legacy_reward_enabled=False  # old task reward is not a developmental drive
        self.pending=[]   # 3단계: 지연 보상 큐
        self.objects={o:dict(langs) for o,langs in OBJECTS.items()}  # 사물->{언어:단어}
        self.obj_attr={}  # 사물 -> 속성(의미범주). 단어와 함께 경험하는 신호.
        self.nouns=[]     # 사전에서 온 명사(문장 어순용)
        self.subjects=[]  # (구) 한국어 사람류
        self.subjects_by_lang={}  # 언어 -> 주어 후보 목록
        self.subj_pairs_by_lang={}  # 언어 -> {동사: [주어]} (영어 nsubj 등)
        self.verbs=[]     # 사전에서 온 동사(문장 어순용)
        self.verbs_by_lang={}  # 언어별 동사 목록
        self.collocations={}   # (구) 한국어 호환용
        self.colloc_by_lang={}  # 언어 -> {동사: [어울리는 명사]} (의미 짝)
        self.vision_cache={}  # 사물 -> 시각특징(한 번 본 건 기억; 사진은 저장 안 함)
        self.sightings={}     # (33) 사물 -> 볼 때마다의 모습들(최대 3) — 일정한지 스스로 본다
        self.vision_cache_sources={}
        self.last_vision=None
        self.last_vision_source=None  # downloaded reference image != camera observation
        self.audio_cache={}   # 사물 -> 청각특징(한 번 들은 건 기억; 소리는 저장 안 함)
        self.audio_cache_sources={}
        self.last_audio=None
        self.last_audio_source=None  # generated/downloaded audio != microphone observation
        self.active_langs=["ko"]   # 환경이 들려주는 언어(기본 한국어)
        self.last_object=None
        self.last_lang=None
        self.last_attr=None
        self.last_word=None
        # Action-dependent local environment state (not a learned answer table).
        self.attention=0
        self.contact=False
        self.noise=0
        self.focus_object=None
    def _best(self, sit):
        if sit not in self.best:
            self.best[sit]=self.rng.choice(ACTIONS)
        return self.best[sit]
    def action_state(self):
        return {"attention": self.attention, "contact": self.contact,
                "noise": self.noise}

    def step(self, action, prev_sit, years):
        self.i+=self.dir
        if self.i>=2:self.i=2;self.dir=-1
        elif self.i<=0:self.i=0;self.dir=1
        # Actions now cause observable consequences on the next observation.
        # gaze increases attention; reach changes contact; cry produces sound;
        # still lets attention and sound fade. These are world mechanics,
        # not answers or rewards injected into the baby's learned memory.
        if action == "gaze":
            self.attention=min(2, self.attention+1)
        elif action == "reach":
            self.contact=True
        elif action == "cry":
            self.noise=2
        elif action == "still":
            self.attention=max(0, self.attention-1)
            self.contact=False
        ch=4  # sensory availability is not a function of elapsed age
        parts=[LIGHT[self.i]]
        if ch>=2:
            parts.append("loud" if self.noise else self.rng.choice(SOUND))
        if ch>=3: parts.append("touch" if self.contact else "notouch")
        if ch>=4: parts.append("left" if self.i<2 else "right")
        if self.noise: self.noise-=1
        # 4단계: 눈앞의 사물 하나 + 환경이 들려주는 단어(활성 언어 중 하나).
        self.last_object = self.last_attr = self.last_word = self.last_lang = None
        self.last_vision = self.last_audio = None
        self.last_vision_source = self.last_audio_source = None
        if not self.objects:
            # 사물이 아직 없음(사전 로드 전/실패) — 이 턴은 사물 없이 넘어간다.
            return tuple(parts), 0.0, None, None
        # Attention lets the same object persist across observations.
        if self.attention and self.focus_object in self.objects:
            obj=self.focus_object
        else:
            obj=self.rng.choice(list(self.objects.keys()))
        self.focus_object=obj
        langs=self.objects[obj]
        avail=[l for l in self.active_langs if l in langs]
        heard_word=None; heard_lang=None
        if avail:
            heard_lang=self.rng.choice(avail)
            if self.rng.random()<0.75:
                heard_word=langs[heard_lang]                 # 정답
            else:
                pool=[L[heard_lang] for L in self.objects.values() if heard_lang in L]
                heard_word=self.rng.choice(pool)             # 잡음(같은 언어 다른 사물)
        self.last_object=obj; self.last_lang=heard_lang; self.last_word=heard_word
        self.last_attr=self.obj_attr.get(obj)   # 이 사물의 속성도 함께
        # ── 시각: 사물을 '본다'. 사진→특징(밝기·색·형태). 글자가 아니라 본 것.
        vsig = self._see(obj)
        if vsig:
            parts.extend(vsig)
        self.last_vision = vsig
        # ── 청각: 사물의 '소리를 듣는다'. 소리→특징(높낮이·세기·길이·거칠기).
        asig = self._hear(obj)
        if asig:
            parts.extend(asig)
        self.last_audio = asig
        sig=tuple(parts)
        # 즉시 보상: 이 상황의 좋은 행동을 했나
        immediate = 1.0 if (self.legacy_reward_enabled and prev_sit is not None and action==self._best(prev_sit)) else 0.0
        # 3단계(4살~): 일부 보상은 시간차로 온다.
        #   prev_sit이 "지연 상황"이고 거기서 reach를 했으면 2틱 뒤에 보상 예약.
        delayed = 0.0
        if self.legacy_reward_enabled and years >= 4.0:
            if prev_sit is not None and self._is_delay_cue(prev_sit) and action=="reach":
                self.pending.append([2, 1.0])
            nxt=[]
            for lr in self.pending:
                lr[0]-=1
                if lr[0]<=0: delayed += lr[1]
                else: nxt.append(lr)
            self.pending=nxt
        return sig, immediate + delayed, heard_word, heard_lang
    def add_object(self, obj, word, lang="ko"):
        if obj not in self.objects: self.objects[obj]={}
        self.objects[obj][lang]=word
    def enable_lang(self, lang):
        if lang not in self.active_langs: self.active_langs.append(lang)
    def _see(self, obj):
        """사물을 본다 → 시각 특징.
           핵심: 진짜 이미지 다운로드를 '그 자리에서 기다리지 않는다'.
           - 이미 본 사물: 기억한 특징을 바로 준다(빠름).
           - 처음 보는 사물: '이미지 받아줘'라고 주문만 남기고 지금은 None.
             별도 일꾼(_img_worker)이 뒤에서 받아와 채운다 → 삶(자동)이 안 멈춘다."""
        if not HAS_VISION:
            self.last_vision_source=None
            return None
        if obj in self.vision_cache:
            v = self.vision_cache[obj]
            self.last_vision_source=self.vision_cache_sources.get(obj, "unknown_cached_image") if v and v != "_pending" else None
            if v == "_pending":
                return None                      # 아직 받는 중
            # (33) 가끔 같은 걸 '다시 본다' — 볼 때마다 모습이 일정한지 스스로 알기 위해
            try:
                s = self.sightings.setdefault(obj, [v] if v else [])
                if v and len(s) < 3 and self.rng.random() < 0.03:
                    self._img_ensure_worker()
                    self.img_queue.append((obj, len(s)))
            except Exception:
                pass
            return v
        # 처음 보는 사물 → 주문만 남기고 넘어간다
        self.last_vision_source=None
        self.vision_cache[obj] = "_pending"   # 중복 주문 방지 표시
        try:
            self._img_ensure_worker()
            self.img_queue.append((obj, 0))
        except Exception:
            self.vision_cache[obj] = None
        return None

    def _img_ensure_worker(self):
        """이미지 받는 별도 일꾼(백그라운드)을 한 번만 띄운다."""
        import threading
        if not hasattr(self, "img_queue"):
            self.img_queue = []
            self.img_lock = threading.Lock()
            self._img_worker_on = False
        if not self._img_worker_on:
            self._img_worker_on = True
            t = threading.Thread(target=self._img_worker, daemon=True)
            t.start()

    def _img_worker(self):
        """주문된 사물의 진짜 이미지를 하나씩 받아 특징을 채운다(삶과 별개로)."""
        import time as _t
        while True:
            obj = None
            try:
                if self.img_queue:
                    item = self.img_queue.pop(0)
                    obj, _nth = item if isinstance(item, tuple) else (item, 0)
            except Exception:
                obj = None
            if obj is None:
                _t.sleep(0.3); continue
            try:
                sig = vision.see(obj, use_real=SETTINGS['real_image'], nth=_nth)
            except Exception:
                sig = None
            # 받은 특징을 채운다(못 받았으면 None으로 — 다음에 다시 시도 가능하게 지움)
            if sig:
                if self.vision_cache.get(obj) in (None, "_pending"):
                    self.vision_cache[obj] = sig
                    self.vision_cache_sources[obj] = "retrieved_image" if SETTINGS["real_image"] else "synthetic_image"
                s = self.sightings.setdefault(obj, [])
                if len(s) < 3:
                    s.append(sig)   # (33) 이번에 본 모습 기록
            else:
                # 진짜 못 봤으면 '_pending' 표시를 지워서 나중에 다시 주문될 수 있게
                if self.vision_cache.get(obj) == "_pending":
                    self.vision_cache[obj] = None
    def _hear(self, obj):
        """사물의 소리를 듣는다 → 청각 특징. 한 번 들은 건 기억(소리 재다운로드/저장 안 함)."""
        if not HAS_AUDIO:
            self.last_audio_source=None
            return None
        if obj in self.audio_cache:
            self.last_audio_source=self.audio_cache_sources.get(obj,"unknown_cached_audio") if self.audio_cache[obj] else None
            return self.audio_cache[obj]
        try:
            sig = audio.hear(obj, use_real=SETTINGS['real_sound'])
        except Exception:
            sig = None
        self.audio_cache[obj] = sig
        if sig: self.audio_cache_sources[obj] = "retrieved_audio" if SETTINGS["real_sound"] else "synthetic_audio"
        self.last_audio_source=("retrieved_audio" if SETTINGS["real_sound"] else "synthetic_audio") if sig else None
        return sig
    def hear_sentence_3(self):
        """세 단어 문장을 들려준다: (주어, 목적어, 동사)와 각 역할.
           아기는 단어와 함께 '역할(주어/목적어/동사)'을 위치로 듣고 순서를 배운다.
           반환: (lang, [(단어,역할),...]) 또는 (None, None)."""
        lang = self.rng.choice([l for l in self.active_langs if l in SENT_ORDER] or ["ko"])
        colloc = self.colloc_by_lang.get(lang, {})
        if not colloc or not self.subjects:
            return None, None
        verbs = [v for v in colloc if colloc[v]]
        if not verbs:
            return None, None
        self.rng.shuffle(verbs)
        verb = verbs[0]
        objs = [o for o in colloc[verb] if o in self.nouns]
        if not objs:
            return None, None
        obj = self.rng.choice(objs)
        # 그 언어의 주어 후보(없으면 이 언어는 세 단어 건너뜀)
        subs = self.subjects_by_lang.get(lang) or (self.subjects if lang == "ko" else [])
        # 영어 등: 그 동사의 주어 짝이 있으면 우선
        sp = getattr(self, "subj_pairs_by_lang", {}).get(lang, {})
        if verb in sp and sp[verb]:
            cand = [s for s in sp[verb] if s in self.nouns] or sp[verb]
            subj = self.rng.choice(cand)
        elif subs:
            subj = self.rng.choice(subs)
        else:
            return None, None
        order = SENT_ORDER.get(lang, "thing_first")
        # 역할 단위로 들려준다(어순은 언어별)
        if order == "thing_first":   # 주어 목적어 동사 (한/일)
            seq = [(subj, "S"), (obj, "O"), (verb, "V")]
        else:                         # 주어 동사 목적어 (영)
            seq = [(subj, "S"), (verb, "V"), (obj, "O")]
        # 70% 정답 순서, 30% 섞음(아기가 옳은 순서를 빈도로 가려내게)
        if self.rng.random() < 0.3:
            self.rng.shuffle(seq)
        return lang, seq

    def hear_sentence(self):
        # 사전에서 온 명사·동사로 두 단어 문장을 들려준다(언어별 어순).
        # 단어를 박지 않는다 — 명사/동사는 사전에서 채워진 것.
        if not self.nouns or not self.verbs:
            return None, None, None
        lang = self.rng.choice([l for l in self.active_langs if l in SENT_ORDER] or ["ko"])
        # 그 언어의 명사·동사로 문장(없으면 전체에서)
        vbl = getattr(self, "verbs_by_lang", {})
        nl = [o for o in self.nouns if lang in self.objects.get(o, {})] or self.nouns
        vl = vbl.get(lang) or self.verbs
        if not nl or not vl:
            return None, None, None
        # 의미 짝: 그 언어의 연어가 있으면 어울리는 명사+동사를 고른다.
        #   (무작위가 아니라 "물 마시다"/"drink water"처럼). 80% 어울리는 짝, 20% 무작위.
        noun = verb = None
        colloc = self.colloc_by_lang.get(lang)
        if colloc and self.rng.random() < 0.8:
            cand_verbs = [v for v in colloc if v in vl]
            self.rng.shuffle(cand_verbs)
            for v in cand_verbs:
                good_nouns = [n for n in colloc[v] if n in nl]
                if good_nouns:
                    verb = v
                    noun = self.rng.choice(good_nouns)
                    break
        if noun is None or verb is None:
            noun = self.rng.choice(nl)
            verb = self.rng.choice(vl)
        thing_first = (SENT_ORDER.get(lang, "thing_first") == "thing_first")
        r = self.rng.random()
        if r < 0.7:        # 정답 어순
            seq = (noun, verb) if thing_first else (verb, noun)
        else:              # 뒤집힘(잡음)
            seq = (verb, noun) if thing_first else (noun, verb)
        return lang, seq[0], seq[1]
    def _is_delay_cue(self, sit):
        # 상황의 첫 신호(밝기)가 bright면 '지연 단서'로 삼는다(아기는 모름)
        return len(sit)>0 and sit[0]=="bright"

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

_SAMPLE_PAGES = {
    "공룡":   {"summary":"공룡은 중생대에 번성한 파충류이다.", "links":["파충류","백악기","조류","멸종"]},
    "파충류": {"summary":"파충류는 척추동물의 한 무리이다.", "links":["동물","뱀","거북","공룡"]},
    "백악기": {"summary":"백악기는 중생대의 마지막 시기이다.", "links":["중생대","공룡","멸종"]},
    "조류":   {"summary":"조류는 날개를 가진 동물이다.", "links":["동물","새","공룡"]},
    "멸종":   {"summary":"멸종은 한 종이 사라지는 것이다.", "links":["동물","공룡"]},
    "동물":   {"summary":"동물은 살아 움직이는 생물이다.", "links":["식물","생물"]},
}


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
        self.current_goal={}      # 지금 부탁받은 것 {word, since, from}
        self.goal_history=[]      # 부탁 기록 [{word, since, done, steps, found}]
        self.open_problems={}     # 풀지 못한 것(포기하지 않고 남김) {단어: {from, since, tries, methods, last, why}}
        self.solved_problems=[]   # 푼 것 [{word, how, tries, methods, at}]
        self.method_state={}      # 예시를 보고 배운 방법·수수께끼(method_learning.MethodLearner)
        self.concept_state={}     # 묶어서 생각한 무리(concepts.ConceptMemory)
        self.hypothesis_state={}  # 세운 가설과 확인한 것(hypotheses.HypothesisBook)
        self.imitation_state={}   # 사람이 하는 걸 보고 배운 것(person_watch.Imitation)
        self.recall_state={}      # 꺼내 보기: 기억 세기와 떠올려 본 기록(recall_practice.RecallPractice)
        self.sleep_state={}       # 잠: 마지막으로 잔 걸음, 잔 횟수, 잠 기록
        self.surprise_state={}    # 놀란 것: 기록과 다시 해 본 결과
        self.lp_state={}          # 배움이 느는 곳: 곳마다 최근 예측이 틀린 정도(learning_progress.LearningProgress)
        self.frame_shapes={}      # 말투마다 '답이 설명의 얼마만큼이었나'(겪은 것) — 일부만 오면 까닭을 묻는 말투
        self.emotion_state={}     # 마음이 크게 움직인 일과 그때 더 세게 기억한 것
        self.step_state={}        # 하던 일을 돕는 말(귀띔)마다 어떤 행동이 맞았나(겪은 것)
        self.social_state={}      # 사람이 곁에 있던 때, 사람이 말하거나 누른 것(같이 보기)
        self.practice_state={}    # 스스로 정한 일을 어떤 길로 해냈나, 늘 하던 길 말고 해 본 것(여러 길 연습)
        self.map_state={}         # 머릿속 지도: 어느 화면에서 무엇을 봤고, 무엇을 누르면 어디로 갔나(겪은 것)
        self.milestone_state={}   # 자라는 단계: 처음 해낸 때(이정표)와 그걸 재는 셈
        self.plan_state={}        # 생각 그릇: 몇 걸음 앞까지 내다보나, 그 깊이의 계획이 잘 맞았나(겪은 것)
        self.chunk_state={}       # 몸에 밴 동작: 여러 번 해낸 행동 순서가 한 덩어리로(겪은 것)
        self.help_state={}        # 먼저 돕기: 사람이 헤매는 걸 보고 알려 준 일, 그때 좋아했나(겪은 것)
        self.mind_state={}        # 남의 마음: 사람이 무엇을 봤나(자리에 있었나), 옮겨진 걸 아는지, 말해 주면 쓸모 있었나
        self.know_state={}        # 아는 느낌: 대답할 거리(어디서 알았나·또렷한가)마다 대답이 맞았던 비율(겪은 것)
        self.speech_state={}      # 말하기: 한 번에 말하는 낱말 수(써 보며 늚), 못 알아들었던 일엔 더 말하기
        self.run_state={}         # 해 보니 실행되는 것: 파일 이름 끝(.exe·.txt 등)마다 [실행됨, 안 됨]
        self.ask_help_state={}    # 도움 청하기: 막혔을 때 부탁한 사람에게 물어본 일, 그때 도와줬나(겪은 것)
        self.people_state={}      # 사람마다 아는 것: 누가 무엇을(어느 무리를) 알고 몰랐나, 누가 무엇을 물었나, 누구에게 알려 줬나
        self.computer_log=[]      # 화면에 보일 최근 일
        self.computer_env_state={}
        self.language_state={}      # 말 배운 것(조각 나누기·틀·반응 단어)
        self.open_questions={}      # 진짜 사람에게 물었는데 아직 대답 없는 것 {단어: {asked, frame, tick}}
        self.pending_utterance={}   # 방금 들은 말에 대해 해 본 것(반응 기다림)
        self._lang=None
        self._env=None
        self.mem_len=mem_len
        self.memory=defaultdict(lambda:defaultdict(int))   # 0단계: 패턴
        self.hist=[]
        self.hits=0; self.chances=0; self.lived=0
        self.world=World()
        self.mood=0.0; self.mood_sum=0.0; self.last_feeling=None
        # 2단계: 행동 가치 (상황->행동->평균보상) + 학습 진척용
        self.q=defaultdict(lambda:{a:0.0 for a in ACTIONS})
        self.qn=defaultdict(lambda:{a:0 for a in ACTIONS})
        self.explore=0.15
        self.trace=deque(maxlen=4)   # 3단계: 최근 (상황,행동)
        self.explored=set()
        self.working_memory=deque(maxlen=5)
        self.word_link=defaultdict(lambda: defaultdict(lambda: defaultdict(int)))  # 사물->언어->단어
        self.obj_attr=defaultdict(lambda: defaultdict(int))  # 사물->속성->경험횟수 (의미)
        self.syntax=defaultdict(lambda: defaultdict(lambda: defaultdict(int)))   # 5단계: 언어->단어->다음단어 빈도
        self.sentences_heard=0
        # B-2: 세 단어 역할 순서 학습. 언어->역할순서튜플 빈도 (예: ('S','O','V'))
        self.sentence_experiences = {}
        self.pair_experiences = []
        self.syntax3=defaultdict(lambda: defaultdict(int))
        # 역할별로 어떤 단어가 오는지(주어자리엔 사람 등) 언어->역할->단어빈도
        self.role_words=defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
        self.words_known=0       # 연결이 잡힌 경험 수
        self.reward_sum=0.0; self.reward_n=0
        self.recent_reward=deque(maxlen=2000)  # 최근 보상(성장곡선용)
        self.growth_curve=[]   # (나이, 그 구간 평균행동성공) 점들
        self._bin_sum=0.0; self._bin_n=0; self._bin_size=200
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
    def predict(self, action=None):
        """Predict the next observation from experienced transitions.

        Prefer previously experienced (observation, action) transitions.
        A partial sensory match is permitted only when at least half of
        the previous observation's features recur. Never use the current
        outcome to make the prediction.
        """
        before=self.last_signal
        if before is not None and action is not None:
            before_set=set(before)
            votes=defaultdict(float)
            for episode in self.episodes:
                if episode.get("source") == "injected":
                    continue
                if episode.get("action") != action or episode.get("before") is None:
                    continue
                old=set(episode["before"])
                if not old or not before_set:
                    continue
                overlap=len(before_set & old)/len(before_set | old)
                if overlap < 0.5:
                    continue
                after=episode.get("after")
                if after:
                    votes[tuple(after)] += overlap
            if votes:
                return max(votes, key=votes.get)
        # Preserve the existing sequence-memory prediction as a fallback.
        k=self._key()
        if k is None or k not in self.memory or not self.memory[k]:
            return None
        return max(self.memory[k],key=self.memory[k].get)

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

    def experiential_context_discriminators(self):
        """Learn which observed features distinguish action consequences.

        Compare change distributions with and without each feature. No semantic
        labels or hidden environment state enter this representation.
        """
        _, stats = self._ltm()
        return {a: v for a, v in stats.discriminators(OBS_SCHEMA).items() if a in ACTIONS}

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
                 self.experiential_context_discriminators(), None)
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

    def _group_bases(self, current, actions):
        """겪은 상황 묶음마다 지금 상황과 닮은 정도(감각·기능, 구별 특징으로 줄임).
        예측과 '얼마나 겪어 봤나'가 같은 값을 쓴다."""
        profiles, profile_support, mix, discriminators, _ = self._episode_statistics()
        _, stats = self._ltm()
        for action, g in stats.groups_for(OBS_SCHEMA, actions):
            old = set(g.before)
            perceptual = 1.0 if old == current else self.sensory_similarity(old, current)
            functional = 1.0 if old == current else self.experiential_context_similarity(old, current, profiles, mix=1.0, support=profile_support, action=action)
            if old != current:
                relevance = discriminators.get(action, {})
                difference = old ^ current
                # 짝 중 하나만 다른 것: 다른 특징마다 그 짝을 찾아본다(둘 다 다르면 안 셈)
                idx = self._pair_index(action, relevance)
                interaction = sum(w for t in difference for other, w in idx.get(t, ()) if other not in difference)
                discount = 1.0 / (1.0 + sum(relevance.get(t, 0.0) for t in difference) + interaction)
                perceptual *= discount
                functional *= discount
            base = (1 - mix[action]) * perceptual + mix[action] * functional
            yield action, g, old, perceptual, functional, base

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
            support[action] += base * sum(v for v in g.rev_mass.values() if v)
            if g.rev_known:
                known[action] += base * g.rev_known
                mass[action] += base * sum(w / (1.0 + abs(self.mood - m / 100.0)) for m, w in g.rev_mood.items())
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
        if observed is not None:
            # One pass over context groups (every remembered experience is in a group).
            for action, g, old, perceptual, functional, base in self._group_bases(current, votes):
                if not base:
                    continue
                for after, mass in g.rev_mass.items():
                    if not mass:
                        continue
                    similarity = base * mass
                    if current != old:
                        removed = old - set(after)
                        added = set(after) - old
                        outcome = tuple(sorted((current - removed) | added))
                        channels[action][0][outcome] += perceptual * mass
                        channels[action][1][outcome] += functional * mass
                    else:
                        outcome = tuple(sorted(set(after)))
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
                    alternatives = forecast["alternatives"]
                    if OBS_SCHEMA == 4:
                        # 컴퓨터 세상: 사람처럼 가능성 높은 몇 가지만 떠올린다(상상 폭 제한).
                        alternatives = sorted(alternatives, key=lambda x: -x["weight"])[:IMAGINE_TOP]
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

    def utterance_reobservation_weights(self, signal=None):
        """Reported speech can motivate observation, never supply an outcome.

        Conflicting continuations in comparable observed contexts contribute
        a bounded drive. Later executed observations reduce that drive, without
        pretending that observation alone resolves the linguistic conflict.
        """
        current = self.last_signal if signal is None else signal
        result = {a: 0.0 for a in ACTIONS}
        if current is None:
            return result
        groups = defaultdict(dict)
        for event in self.pair_experiences:
            c = event.get("context")
            if not c or c.get("source") != "simulated_environment":
                continue
            action = c.get("action")
            if action not in result:
                continue
            similarity = self.sensory_similarity(current, c["signal"])
            if not similarity:
                continue
            key = (action, event["lang"], event["words"][0])
            word = event["words"][1]
            previous = groups[key].get(word, (0.0, -1))
            groups[key][word] = (max(previous[0], similarity), max(previous[1], event["tick"]))
        for (action, _, _), words in groups.items():
            if len(words) < 2:
                continue
            strengths = sorted((v[0] for v in words.values()), reverse=True)
            last = max(v[1] for v in words.values())
            observations = sum(count * self.sensory_similarity(current, list(after))
                for after, count in self._ltm()[1].reobservations_after(OBS_SCHEMA, action, last).items())
            result[action] = max(result[action], strengths[1] / (1.0 + observations))
        return result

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
            if OBS_SCHEMA == 4 and alternatives:
                # 컴퓨터 세상: 가능성 대부분(PROSPECT_MASS)을 차지하는 결과만 떠올린다(아주 드문 것은 안 떠올림)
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
        speech_drive = self.utterance_reobservation_weights()
        prospective = self.prospective_exploration_weights(forecasts)
        # Future coverage is relative to the current context: a common
        # baseline must not dilute differences between imagined outcomes.
        baseline = sum(f["exploration_weight"] for f in forecasts.values()) / len(ACTIONS)
        weights = {a: w * (1.0 + speech_drive[a]) * (1.0 + prospective[a] / baseline)
                   for a, w in weights.items()}
        if OBS_SCHEMA == 4:
            # 컴퓨터 세상: '내가 하면 뭔가 바뀌는' 행동에 끌린다(타고난 끌림, 보상 아님).
            # 겪어 보니 아무것도 안 바뀌는 행동은 덜 하게 된다. 조금은 계속 해 본다.
            effect = self.expected_change(forecasts)
            weights = {a: w * (0.2 + effect[a]) for a, w in weights.items()}
        return random.choices(ACTIONS, weights=[weights[a] for a in ACTIONS], k=1)[0]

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
                path = random.choices(repair_paths, weights=[p["weight"] * self.plan_reliability(p["steps"]) for p in repair_paths], k=1)[0]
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
        path = random.choices(paths, weights=weights, k=1)[0]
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

    def _record_injected_signal(self, signal):
        """Unverified external input is an experience, not a world transition."""
        if not isinstance(signal, (tuple, list)) or not signal or not all(
                isinstance(v, str) and v.strip() for v in signal):
            raise ValueError("invalid injected signal")
        actual = list(signal)
        self.lived += 1
        self.episodes.append({"tick": self.lived, "action": None,
                              "executed_action": None, "before": None,
                              "after": actual, "reward": None,
                              "object": None, "heard_word": None, "heard_lang": None,
                              "vision": None, "audio": None, "source": "injected",
                              "world_before": None, "world_after": None,
                              "prediction_before_action": None, "prediction_correct": None,
                              "vision_source": None, "audio_source": None, "word_source": None})
        self._remember(self.episodes[-1])
        return {"t": self.lived, "seen": actual.copy(), "guess": None,
                "status": "observed", "action": None, "reward": None,
                "mood": round(self.mood, 3), "feeling": self.last_feeling}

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
    def _active_world(self):
        """지금 사는 세상. legacy면 예전 World, computer면 ComputerWorld."""
        if SETTINGS.get('world') != 'computer':
            return self.world
        want = "screen" if SETTINGS.get('screen') else ("internet" if SETTINGS.get('internet') else "simulation")
        env = getattr(self, "_env", None)
        if env is None or getattr(env.source, "kind", None) != want:
            import computer_world as cw
            files = None
            old_watch = getattr(env, "watcher", None) if env is not None else None
            if old_watch is not None and hasattr(old_watch.events, "stop"):
                old_watch.events.stop()      # 세상을 바꾸면 예전 '사람 보기'는 끈다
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
                src = cw.SimSource(_sim_entries())
                person = None
                files = cw.SimFiles(_sim_entries())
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
            goal = (getattr(self, "current_goal", None) or {}).get("word")
            if goal and hasattr(env.person, "waiting_for"):
                env.person.waiting_for = goal
            self._env = env
            if getattr(self, "_lang", None) is not None:
                self._lang[0].add_prior(getattr(src, "vocab", ()))
        return env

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
        def interest(word):
            # 궁금함 + 누를 수 있음 + 새로움. 많이 읽었거나, 물어도 '몰라'만 들었거나
            # 못 알아들었다는 반응만 받은 건 덜 궁금하다.
            link = 1.0 if env.screen.resolve(word) else 0.0
            # 본 횟수는 내가 단어를 나눈 대로 센다(본 것과 같은 이름으로 봐야 새로움이 줄어든다)
            key = word if word in seen else morph.split(word)[0]
            novelty = 1.0 / (1.0 + seen.get(key, {}).get("글자로만", 0))
            dead_ends = sum(1 for a in heard.get(word, [])
                            if a.get("text") == "몰라" or a.get("understood") is False)
            dead_ends += 1 if word in (getattr(self, "open_questions", None) or {}) else 0   # 물어 놓고 기다리는 중
            opened = read.get(word, {}).get("times", 0) + seen.get(word, {}).get("열어봄", 0)
            # 요즘 배움이 느는 곳(무리)의 말이면 더 끌린다
            grow = 1.0 + self.LP_WEIGHT * lpm.pull(self._region_of(word)) if self._region_of(word) else 1.0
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
        if self._leads_elsewhere(self._node_of(env.screen), tgt):
            return False            # 전에 눌러 보니 찾는 게 아닌 곳(폴더 등)으로 갔다
        return any(env.screen.resolve(t) == tgt for t in env.screen.visible())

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
            if keep:
                cands = keep                # 눌러 보니 폴더였던 것은 빼고(다 그렇다면 그대로)
            kinds = self._goal_kinds()
            # 실행해야 하는 부탁이면 파일로 가는 것은 거쳐 가는 길(프로그램 파일을 열어야 실행한다) — 바라는 종류가 아니어도 빼지 않음
            passing = ("file",) if self._wants_output() else ()
            wrong = [c for c in cands if self._leads_to(here, c) not in (None,) + tuple(kinds) + passing]
            if wrong and len(wrong) < len(cands):
                # 눌러 보니 지금 바라는 종류가 아니던 것은 빼고(이번에 반응 없던 종류 등) — 아직 안 눌러 본 건 해 볼 만하다
                # (전에는 눌러 봐서 아는 것만 골라서, 같은 이름의 프로그램처럼 안 눌러 본 걸 끝내 안 해 봤다)
                cands = [c for c in cands if c not in wrong]
            tried = [c for c in cands if c not in (g.get("no_run") or [])]
            if tried and self._wants_output():
                cands = tried               # 실행해 봤는데 안 된 것은 빼고(같은 이름의 다른 것을 해 봄)
            counts = self._language()[1].form_counts(g.get("frame")) if g.get("frame") else {}
            if len(set(cands)) > 1:
                score = {c: random.betavariate(1 + counts.get(c[len(goal):], 0), 1 + sum(counts.values()) - counts.get(c[len(goal):], 0))
                         for c in sorted(set(cands))}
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
        return random.choices([f[1] for f in found], weights=[f[0] for f in found], k=1)[0]

    CONTENT_KINDS = ("page", "file", "output")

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
        """찾던 것에 손을 뻗을 때: 실행해야 하는 부탁이면, 목록에서 바로 실행할 수 있는 곳(진짜 화면: 두 번 누르기)은 실행,
        아니면 먼저 연다(누르기)."""
        if self._wants_output() and hasattr(w, "person_steps"):
            return "run"
        return "follow"

    def _at_target_file(self, w):
        """찾던 것을 열어 놓은 화면인가(그 이름의 파일 화면). 이번 일에서 실행해 봤는데 안 된 파일이면 아님
        (같은 이름의 글 파일 '시계.txt'를 열어 놓고 실행을 되풀이하지 않게)."""
        g = getattr(self, "current_goal", None) or {}
        goal = g.get("word")
        t = w.screen.title or ""
        if self._file_name(getattr(w.screen, "source", None)) in (g.get("no_run") or []):
            return False
        return bool(goal) and w.screen.kind == "file" and (t == goal or t.rsplit(".", 1)[0] == goal)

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
            # 가설을 확인하러 갔던 길: 써 본 방법을 가설에 남겨, 다음에는 덜 해 본 방법부터
            h = self._hypotheses().items.get(g["hypothesis"])
            if h is not None:
                hm = h.setdefault("methods", {})
                for k, v in (g.get("methods") or {}).items():
                    hm[k] = hm.get(k, 0) + v
                h["trips"] = h.get("trips", 0) + 1
        self.goal_history.append({"word": g["word"], "since": g.get("since"), "done": self.lived,
                                  "steps": self.lived - (g.get("since") or self.lived),
                                  "found": found, "how": how, "from": g.get("from")})
        if g.get("from") in self.PERSON_SOURCES:
            st = self._steps()
            st["tasks"] = (st["tasks"] + [[self.lived, g.get("helped", 0), bool(found)]])[-400:]
        if g.get("asked_help"):
            self._asks()["done_after" if found else "not_after"] += 1
        if found:
            c = self._growth()["counts"]
            if g.get("from") in self.PERSON_SOURCES:
                c["person_found"] = c.get("person_found", 0) + 1
                if not g.get("helped"):
                    c["alone_found"] = c.get("alone_found", 0) + 1
            elif g.get("from") in ("self", "hypothesis"):
                c["self_found"] = c.get("self_found", 0) + 1
        self._chunk_end(g, found)
        self._note_way(g, found)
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

    def _pick_problem(self):
        """할 일이 없을 때: 못 푼 것을 다시 꺼내거나(시간이 지난 것), 자꾸 마주친 모르는 것을 스스로 목표로 정한다."""
        if (getattr(self, "current_goal", None) or {}).get("word"):
            return
        probs = getattr(self, "open_problems", None) or {}
        due = [(p.get("last", 0), w) for w, p in probs.items() if self.lived - p.get("last", 0) >= REVISIT_GAP]
        if due and random.random() < REVISIT_PROB:
            _, w = min(due)
            p = probs[w]
            self.current_goal = {"word": w, "since": self.lived, "from": "retry", "origin": p.get("from"),
                                 "tried": dict(p.get("methods") or {}), "methods": {}}
            self._clog(f"🔁 다시 해 보기: '{w}' ({p.get('tries', 0) + 1}번째, 덜 해 본 방법부터)")
            return
        if random.random() < self.HYPO_TEST_PROB:
            h = self._hypotheses().to_test(getattr(self, "read_pages", {}))
            if h is not None:
                self.current_goal = {"word": h["about"], "since": self.lived, "from": "hypothesis",
                                     "hypothesis": h["id"], "methods": {}, "tried": dict(h.get("methods") or {})}
                self._clog(f"🔬 확인하러 감: {h['claim']}")
                return
        cur = getattr(self, "curiosity", None) or {}
        read = getattr(self, "read_pages", {})
        gaps = (getattr(self, "know_state", None) or {}).get("gaps") or {}
        open_gaps = [w for w in gaps if w not in read and w not in probs]
        if open_gaps and random.random() < self.GAP_SEEK_PROB:
            w = max(reversed(open_gaps), key=lambda x: gaps[x].get("tick", 0))   # 가장 최근에 몰랐던 것부터
            self.current_goal = {"word": w, "since": self.lived, "from": "self", "gap": True, "methods": {}}
            self._clog(f"🔎 몰랐던 걸 알아내러 감: '{w}' (물었을 때 몰랐음)")
            return
        cands = [(n, w) for w, n in cur.items() if isinstance(n, (int, float)) and n >= SELF_GOAL_CURIOSITY
                 and w not in read and w not in probs]
        if cands and random.random() < SELF_GOAL_PROB:
            _, w = max(cands)
            self.current_goal = {"word": w, "since": self.lived, "from": "self", "methods": {}}
            self._clog(f"🤔 스스로 알아내기로 함: '{w}' ({cur[w]}번 마주침)")

    def _try_new_method(self, action):
        """다시 해 보는 중이면, 전에 덜 해 본 방법(행동)을 먼저 고른다."""
        g = getattr(self, "current_goal", None) or {}
        if g.get("from") not in ("retry", "hypothesis") or random.random() >= TRY_NEW_PROB:
            return action
        tried = dict(g.get("tried") or {})
        for k, v in (g.get("methods") or {}).items():
            tried[k] = tried.get(k, 0) + v
        least = min(tried.get(a, 0) for a in ACTIONS)
        options = [a for a in ACTIONS if tried.get(a, 0) == least]
        return random.choice(options)

    PUZZLE_WORK_PROB = 0.2   # 걸음마다 이 확률로 남겨 둔 수수께끼를 조금씩 풀어 본다(잊지 않고 끈질기게)
    PUZZLE_BUDGET = 8        # 한 번에 써 보는 방법 수

    def _methods(self):
        ml_ = getattr(self, "_mlearner", None)
        if ml_ is None:
            import method_learning
            ml_ = method_learning.MethodLearner()
            ml_.restore(getattr(self, "method_state", None) or {})
            self._mlearner = ml_
        return ml_

    def _learn_methods_from(self, text, where, tick):
        """읽은 글: 예시(A → B)에서 방법을 배우고, 말 같지 않은 글은 수수께끼로 남긴다."""
        try:
            events = self._methods().observe(text, where, tick)
        except Exception as e:
            self._clog(f"⚠ 방법 배우기 중 오류: {type(e).__name__}")
            return
        for kind, what in events:
            if kind == "learned":
                t = self._mlearner.tools.get(what) or {}
                self._clog(f"🧩 방법 배움: {what} ({t.get('steps')}) — '{where}'의 예시를 보고")
            elif kind == "puzzle":
                self._clog(f"❔ 이상한 글을 봄: '{what[:30]}' — 수수께끼로 남김")

    def _work_on_puzzles(self, tick):
        ml_ = self._methods()
        if not ml_.puzzles or random.random() >= self.PUZZLE_WORK_PROB:
            return None
        r = ml_.work(self.PUZZLE_BUDGET, tick)
        if r and r.get("solved"):
            self._clog(f"💡 수수께끼 풂: '{r['text'][:24]}' → '{r['answer'][:30]}' ({r['how']}, {r['tries']}번째 시도)")
            self._feel(self.EMO_AHA, "아하(수수께끼 풂)")
        return r

    CONCEPT_REBUILD = 5      # 새로 읽은 페이지가 이만큼 쌓이면 다시 묶어 본다
    HYPO_TEST_PROB = 0.05    # 할 일이 없을 때 이 확률로 가설을 확인하러 간다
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
        if not text or text in ("몰라", "응?"):
            return
        morph, _ = self._language()
        for h in self._hypotheses().check(word, morph.segments(text), self._concepts(), "물어서", tick):
            self._clog(f"🔬 가설 확인: {h['claim']} → {h['status']} (물어서)")
            self._why_after_wrong(h)

    IMITATE_PROB = 0.3       # 사람이 이 화면에서 했던 게 있으면 이 확률로 따라 해 본다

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
        """사람이 이 프로그램에서 하던 것이 지금 할 수 있으면 따라 해 본다."""
        if not hasattr(w, "person_steps") or random.random() >= self.IMITATE_PROB:
            return action, planned_steps, plan_origin
        import person_watch
        im = self._imitation()
        vis = [w.screen.resolve(t) or t for t in w.screen.visible()]
        sug = im.suggest(person_watch.app_of(w.screen.title), vis, im.last_key)
        if sug is None:
            return action, planned_steps, plan_origin
        act, what, _n = sug
        if act in ("follow", "run", "search") and what:
            w.focus = what
        self._imitating = f"{act}|{what}"
        self._clog(f"🪞 따라 해 봄: {act} '{what[:30]}'")
        return act, [], "unplanned"

    RECALL_PROB = 0.1        # 할 일이 없을 때 이 확률로 흐려진 기억을 보지 않고 떠올려 본다

    def _recall(self):
        rc = getattr(self, "_recall_mem", None)
        if rc is None:
            import recall_practice
            rc = recall_practice.RecallPractice(random.Random(self.lived + 41))
            rc.restore(getattr(self, "recall_state", None) or {})
            self._recall_mem = rc
        return rc

    def _practice_recall(self, tick):
        """꺼내 보기: 흐려지기 시작한 것을 보지 않고 떠올려 보고, 적어 둔 글과 맞춰 본다.
        못 떠올리면 다시 읽으러 간다(사람이 '잊었네, 다시 보자' 하듯)."""
        if (self.current_goal or {}).get("word") or random.random() >= self.RECALL_PROB:
            return None
        rc = self._recall()
        due = rc.due(tick)
        if not due:
            return None
        word = due[0]
        page = (getattr(self, "read_pages", {}) or {}).get(word) or {}
        if not page.get("text"):
            return None
        morph, _ = self._language()
        truth = [x for x in morph.segments(page["text"]) if x and not x.startswith("~")]
        stored = list((self._semantic.cooc.get(word) or {}).keys())    # 머릿속 연결(읽을 때 생긴 것)
        r = rc.attempt(word, stored, truth, tick)
        if r is None:
            return None
        if r["ok"]:
            self._clog(f"💭 떠올림: '{word}' ({int(r['share'] * 100)}% 기억, {r['gap']}걸음 만에)")
        else:
            self._clog(f"🤔 잘 기억 안 남: '{word}' ({int(r['share'] * 100)}%) — 다시 읽으러 감")
            self._wonder(word)
            self.current_goal = {"word": word, "since": self.lived, "from": "recall", "methods": {}}
        return r

    SLEEP_AFTER = 1500       # 다 자라면 이만큼 깨어 있다가 잔다(걸음, 가장 긴 것). 사람이 부탁한 걸 하는 중이면 미룬다.
    # 단계마다 한 번에 깨어 있는 걸음(어릴수록 자주 잔다). 자랄수록 잠이 줄고 낮잠도 사라진다는 방향은
    # 연구(NSF 2015: 신생아 하루 14~17시간 → 어른 7~9시간)에서 왔고, 숫자 자체는 정해 둔 값.
    SLEEP_BY_STAGE = (250, 350, 500, 700, 900, 1100, 1300, 1500)

    def _awake_span(self):
        """지금 단계에서 한 번에 깨어 있는 걸음(단계는 20걸음마다 잰 값을 씀). SLEEP_AFTER보다 길지는 않음."""
        stage = int((getattr(self, "milestone_state", None) or {}).get("stage") or 0)
        spans = self.SLEEP_BY_STAGE
        return min(self.SLEEP_AFTER, spans[max(0, min(stage, len(spans) - 1))])

    def _maybe_sleep(self, tick):
        st = getattr(self, "sleep_state", None)
        if not isinstance(st, dict) or not st:
            st = self.sleep_state = {"last": tick, "count": 0, "log": []}
        if (self.current_goal or {}).get("from") in self.PERSON_SOURCES:
            return None
        if tick - st.get("last", tick) >= self._awake_span():
            return self._sleep(tick)
        return None

    def _sleep(self, tick):
        """잠: 깨어 있는 동안 겪은 것을 다시 돌려 본다.
        - 읽고 떠올린 것을 굳힌다(약했던 것일수록 더).
        - 단어 나누기가 늘었으면 예전에 읽은 글도 다시 나눠 뜻을 정리한다.
        - 다시 묶어 보고(묶어서 생각하기) 새 가설을 세운다.
        - 남겨 둔 수수께끼를 평소보다 길게 생각해 본다."""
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
        solved = 0
        ml_ = self._methods()
        for _ in range(min(5, len(ml_.puzzles))):
            r = ml_.work(60, tick)
            if r and r.get("solved"):
                solved += 1
                self._clog(f"💡 자다가 풂: '{r['text'][:24]}' → '{r['answer'][:30]}' ({r['how']})")
        rec = {"tick": tick, "깨어 있던 걸음": tick - since, "단계": int((getattr(self, "milestone_state", None) or {}).get("stage") or 0),
               "굳힌 것": len(firmed),
               "무리": len(self._concepts().groups), "새 무리": max(0, len(self._concepts().groups) - groups_before),
               "자다가 푼 수수께끼": solved}
        st["log"] = (st.get("log", []) + [rec])[-30:]
        st["count"] = st.get("count", 0) + 1
        st["last"] = tick
        self._clog(f"😴 잠: 깨어 있던 {rec['깨어 있던 걸음']}걸음 동안 겪은 것 {len(firmed)}개를 다시 돌려 봄"
                   f"(약했던 것일수록 더 굳힘), 다시 묶기, 수수께끼 생각")
        return rec

    SURPRISE_AT = 0.5        # 이만큼 자신 있던 예측이 틀리면 '놀람'
    PERSON_SOURCES = ("human", "simulation")   # 사람이 준 부탁(진짜 사람·시뮬 사람)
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
        if where and g.get("from") not in self.PERSON_SOURCES:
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
        if not frame or not text or text in ("몰라", "응?") or not page.get("text"):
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
        _, f = self._language()
        asked = set(f.question_frames())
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
    EMO_AHA = 0.7            # 수수께끼가 풀린 '아하'
    EMO_TEACH = 0.4          # 사람이 알려 줌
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
        self._ask_tick()
        if not isinstance(getattr(self, "grounding", None), dict):
            self.grounding = {}
        if not isinstance(getattr(self, "curiosity", None), dict):
            self.curiosity = {}
        vocab = getattr(env.source, "vocab", set())
        visible = env.screen.visible() if env.last_effect in ("new", "more") else []
        morph, _frames = self._language()
        for token in visible:
            # 누를 수 있는 글자면 링크 이름, 아니면 스스로 배운 단어 나누기로 앞부분
            word = env.screen.resolve(token) or morph.split(token)[0]
            g = self.grounding.setdefault(word, {"본적": 0, "들은적": 0, "글자로만": 0, "기분합": 0.0, "기분n": 0})
            g["글자로만"] = g.get("글자로만", 0) + 1
            if (env.screen.resolve(token) or word in vocab) and word not in self.read_pages:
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
                self._learn_methods_from(text, title, tick)
                self._think_in_groups(title, text, tick)
                self.curiosity.pop(title, None)
                self._close_gap(title)
                rp["gist"] = self._make_gist(title, text)
                self.explored.add(title)
                if read["kind"] == "page":
                    self._look_and_listen(title, tick)
                self._clog(f"📖 '{title}' 읽음 — {text[:40]}")
            for a in self.heard_answers.get(title, []):
                if a.get("text") not in (None, "몰라"):
                    a["matches_reading"] = (a["text"] == text)
        elif (read and read["kind"] == "answer" and read.get("first_chunk") and getattr(env, "last_answer", None)
              and env.last_answer.get("waiting")):
            # 진짜 사람에게 물었다: 대답은 사람이 화면에서 할 때 듣는다(answer_question)
            ans = env.last_answer
            if not isinstance(getattr(self, "open_questions", None), dict):
                self.open_questions = {}
            self.open_questions[ans.get("word") or read["title"]] = {
                "asked": ans.get("asked"), "frame": getattr(self, "_asked_frame", None), "tick": tick}
            self._clog(f"❓ '{ans.get('asked')}' 물어봄 — 사람 대답 기다림")
        elif (read and read["kind"] == "answer" and read.get("first_chunk") and getattr(env, "last_answer", None)
              and env.last_answer.get("nobody")):
            self._clog(f"🙊 '{env.last_answer.get('word')}' 물었는데 아무도 없어 대답이 없음")
        elif read and read["kind"] == "answer" and read.get("first_chunk") and getattr(env, "last_answer", None):
            # '뒤로'로 예전 대답 화면에 돌아간 건 새로 들은 게 아니다
            ans = env.last_answer
            word = ans.get("word") or read["title"]
            self._person_here(tick, [word])                 # 물었더니 사람이 대답했다(사람이 곁에 있음)
            rec = {"text": ans.get("text"), "tick": tick, "from": ans.get("who") or getattr(env.person, "kind", None)}
            if ans.get("understood") is not False:
                self._note_knows(rec["from"], word, rec["text"] not in (None, "몰라", "응?", "…"))
            page = self.read_pages.get(word)
            if page and rec["text"] not in (None, "몰라"):
                rec["matches_reading"] = (rec["text"] == page.get("text"))
            self.heard_answers.setdefault(word, []).append(rec)
            # 내가 물은 말투를 사람이 알아들었나(못 알아들으면 갸웃하는 반응 — 타고난 신호처럼 본다).
            # 알아듣고 '몰라'라고 한 건 말투는 통한 것이다.
            answered = bool(ans.get("understood"))
            self._language()[1].learn_ask(getattr(self, "_asked_frame", None), answered)
            rec["asked"] = ans.get("asked")
            rec["understood"] = answered
            if ans.get("recast"):
                self._hear_recast(ans["recast"], word)
            g_now = self.current_goal or {}
            if g_now.get("word") and str(word).rsplit(".", 1)[0] == str(g_now["word"]).rsplit(".", 1)[0] and (
                    not answered or rec["text"] in (None, "몰라", "응?")):
                g_now["ask_fail"] = g_now.get("ask_fail", 0) + 1      # 찾는 걸 물어봤는데 소용없었다
            if answered:
                self._hear_for_hypotheses(word, rec["text"], tick)
                self._note_answer_shape(getattr(self, "_asked_frame", None), word, rec["text"])
            self._heard_why(word, rec["text"])
            self._clog(f"👂 '{word}' 물어봄 — 들은 말: {str(rec['text'])[:40]}")
            g = self.current_goal or {}
            if (g.get("word") == word and g.get("from") in ("self", "retry") and answered
                    and rec["text"] not in (None, "몰라", "응?")):
                self._finish_goal(True, "물어서 들음")
        self._see_person(env, tick)
        if getattr(self, "_imitating", None):
            self._imitation().result(self._imitating, env.last_effect in ("new", "more"))
            self._imitating = None
        for info in getattr(env, "guard_events", None) or []:
            line = f"🛡 내려받은 파일 '{info.get('name')}': {info.get('verdict')}" + (f" ({info.get('why')})" if info.get("why") else "")
            self._clog(line)
            if info.get("verdict") not in ("깨끗",):
                print(line)
        for mv in getattr(env, "world_seen", None) or []:
            self._see_move(mv, env, tick)          # 세상에서 생긴 일(사람이 말하기 전에 일어남)
        ev = env.last_event
        if ev:
            kind = ev.get("type")
            if kind == "utter":
                self._hear_utterance(ev.get("text", ""), getattr(env.person, "kind", None), env)
            elif kind == "tone":
                self._hear_tone(ev.get("text", ""), bool(ev.get("good")))
                if ev.get("expand"):
                    self._hear_expansion(ev.get("word"), ev["expand"], getattr(env.person, "kind", None))
            elif kind == "teach":
                self._hear_teaching(ev, getattr(env.person, "kind", None))
            elif kind == "thanks":
                self._thanked(ev.get("text", ""))
                self._mind_reply(True, ev.get("text", ""))
            elif kind == "knew":
                self._mind_reply(False, ev.get("text", ""))
            elif kind in ("away", "back"):
                self._person_left(kind == "away", env, tick)
        self._quiet_check(env, ev, tick)              # 보여 주고 있는데 반응이 없나(말 없는 '아니')
        self._run_note(env, action)                   # 연 파일을 실행해 봤으면 됐나
        pend = getattr(self, "pending_utterance", None) or {}
        if pend and tick - pend.get("tick", tick) >= self.UTTERANCE_PATIENCE:
            # 반응이 끝내 없었다: 해 본 것이 맞았는지 모른 채 끝 → 맞지 않았던 것으로 배운다
            m, f = self._language()
            f.update(pend["frame"], pend["option"], False, tick)
            self._clog(f"⌛ '{pend['text']}' — 반응 없음 ({self._OPT_KO[pend['option']]})")
            self.pending_utterance = {}
        self._map_note(env, action)
        self._speech_tick()
        self._watch_seeking(env, tick)
        self._mind_step(env, tick)
        fev = getattr(env, "friend_event", None)
        if fev:
            self._friend_heard(fev, env, tick)
        self._people_step(env, tick)
        self._plan_check(action)
        run = getattr(self, "_chunk_run", None)
        if run and (env.last_event or {}).get("type") == "utter":
            self._chunk_finish(False, "사람이 말을 걸어 멈춤", count=False)
        if tick % 20 == 0:
            self._growth_stage()
        self._work_on_puzzles(tick)
        self._practice_recall(tick)
        self._surprise_retest(env, action)
        stp = getattr(self, "_step", None)
        if stp and stp.get("did") and not stp.get("judged") and tick - stp.get("did_tick", -10) <= 1 and not env.last_event:
            self._step_judge(True, "다시 말하지 않음")      # 해 보자마자 사람이 고쳐 말하지 않았다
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
            if action in self.WAY_KEYS and env.screen.kind == "error":
                # 넘어졌다(그 길이 막힘): 자꾸 막히면 이번 일은 다른 길로 간다
                fails = g.setdefault("way_fails", {})
                fails[action] = fails.get(action, 0) + 1
                if fails[action] >= self.WAY_FAIL_SWITCH and action not in (g.get("avoid") or []):
                    g["avoid"] = list(g.get("avoid") or []) + [action]
                    g["switched"] = True
                    self._clog(f"🧱 '{goal}': {self._WAY_KO.get(action, action)} 길이 자꾸 막힘 → 이번엔 다른 길로")
            pend = getattr(self, "pending_utterance", None) or {}
            waiting_tone = bool(g.get("frame")) and pend.get("frame") == g.get("frame") and pend.get("word") == goal
            # 말로 받은 부탁은 사람 반응으로 끝난다(보여 줬다고 내가 생각해도, 사람이 좋아해야 끝)
            on_it = env.screen.title == goal or (env.screen.kind == "screen" and goal in (env.screen.title or ""))
            if not waiting_tone and (env.screen.kind in self._goal_kinds() or env.screen.kind == "screen") and on_it:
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
            env = self._active_world() if SETTINGS.get('world') == 'computer' else None
            if env is not None and hasattr(env.person, "say"):
                env.person.say({"type": "request", "word": word, "text": f"{word} 찾아줘"})
            if env is not None and hasattr(env.person, "waiting_for"):
                env.person.waiting_for = word
            self._clog(f"🙋 부탁 받음(채팅): '{word}' 찾아줘")
            self.save()
            return self.current_goal

    # ───────────── 말 (겪어서 배우기) ─────────────
    UTTERANCE_PATIENCE = 40
    _OPT_KO = {"find": "찾아보기", "answer": "대답하기", "ignore": "그냥 듣기"}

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

    def _answer_text(self, word):
        """대답: 직접 읽은 것 → 들은 것 → 모르면 '몰라'. 읽은 적도 들은 적도 없으면 지어내거나 그 말을 되풀이하지 않고
        모른다고 한다 — 모른다고 하면 사람이 알려 준다(사용자가 정함 2026-12-02: '몰라'는 처음부터 쓸 수 있음)."""
        page = self.read_pages.get(word)
        if page:
            text, faded = self._recall_text(word)
            if faded:
                st = self._knows()
                st["gist_said"] = st.get("gist_said", 0) + 1
                return text, "📖 읽었지만 흐림(요지만)"
            return text, "📖 직접 읽음"
        heard = [a for a in self.heard_answers.get(word, []) if a.get("text") not in (None, "몰라")]
        if heard:
            return heard[-1]["text"], "👂 들은 것(확인 안 됨)"
        return "몰라", "🤷 모름(읽은 적도 들은 적도 없음)"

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
                n = sum(a + b - (3 if o == "ignore" else 2) for o, (a, b) in v.items())
                if n <= 0:
                    continue
                frames.append({"틀": key, "겪은 횟수": int(n),
                               "믿음": {self._OPT_KO[o]: round(a / (a + b), 2) for o, (a, b) in v.items()}})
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
                "예시를 보고 배운 방법": self._methods().view(),
                "묶어 생각한 것": self._concepts().view(),
                "가설": self._hypotheses().view(),
                "사람을 보고 배운 것": self._imitation().view(),
                "꺼내 보기": self._recall().view(self.lived),
                "놀란 것": list((getattr(self, "surprise_state", None) or {}).get("log", [])[-8:]),
                "배움이 느는 곳": self._lp().view(),
                "마음이 움직인 일": list((getattr(self, "emotion_state", None) or {}).get("log", [])[-8:]),
                "도움말로 배운 것": self._step_view(),
                "사람과 함께 배운 것": self._social_view(),
                "여러 길 연습": self._practice_view(),
                "머릿속 지도": self._map_view(),
                "자라는 단계": self._growth_view(),
                "생각 그릇": self._plan_view(),
                "몸에 밴 동작": self._chunk_view(),
                "먼저 돕기": self._help_view(),
                "남의 마음": self._mind_view(),
                "아는 느낌": self._know_view(),
                "말하기": self._speech_view(),
                "사람마다 아는 것": self._people_view(),
                "해 보니 실행되는 것": self._run_view(),
                "도움 청하기": self._ask_view(),
                "잠": {"잔 횟수": (getattr(self, "sleep_state", None) or {}).get("count", 0),
                       "한 번에 깨어 있는 걸음(단계에 따라)": self._awake_span(),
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
                n = sum(a + b - (3 if o == "ignore" else 2) for o, (a, b) in v.items())
                if n <= 0:
                    continue
                bel = {o: a / (a + b) for o, (a, b) in v.items()}
                best = max(bel, key=bel.get)
                frames.append({"말투": key, "뜻": self._OPT_KO[best], "믿음": round(bel[best], 2), "겪은 수": int(n)})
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
                          "links": [n for n in (scr.resolve(t) for t in words) if n][:12]}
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
            }

    def _heard_view(self, k=10):
        """화면용: 사람에게 들어서 안 것(최근 것부터) — 누가 알려 줬고, 읽어서 확인했나(맞음·다름·아직)."""
        rows = []
        for w, recs in (getattr(self, "heard_answers", {}) or {}).items():
            for r in recs or []:
                t = r.get("text")
                if not t or str(t).strip(" ?") in ("몰라", "응", "…"):
                    continue
                rows.append((r.get("tick") or 0, w, r))
        rows.sort(key=lambda x: -x[0])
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
        heard = [a for a in self.heard_answers.get(word, []) if a.get("text") not in (None, "몰라")]
        return {"word": word, "읽은 설명": page.get("text"), "출처": page.get("source"),
                "읽은 횟수": page.get("times", 0),
                "함께 나온 말": self._semantic.related(word),
                "넓은 말 후보": self._semantic.broader(word),
                "비슷한 말": self._semantic.similar(word),
                "생김새가 비슷한 말": self.looks_like(word),
                "묶음": self._group_view(word),
                "기억 남은 정도": round(self._recall().retention(word, self.lived), 2) if word in self._recall().items else None,
                "가설": [{"가설": h["claim"], "상태": h["status"]} for h in self._hypotheses().about(word)],
                "들은 말": [a["text"] for a in heard[-3:]],
                "들은 말이 읽은 것과 맞음": [a.get("matches_reading") for a in heard[-3:]],
                "기억 속 순간": len(self.recall(word, limit=1000))}

    def _compose_question(self, word, frame=None):
        """배운 질문 틀에 단어를 넣어 묻는 말을 만든다. 끝부분(~이/~가 등)은 받침 소리에 맞게,
        들은 말에서 배운 대로 고른다. 아직 질문 틀을 모르면 단어만 말한다."""
        if not word:
            return None, None
        m, f = self._language()
        frame = frame or f.choose_question()
        if not frame:
            return word, None
        parts = frame.split()
        out = []
        for i, part in enumerate(parts):
            if part == "_":
                out.append(word)
            elif part.startswith("~") and i > 0 and parts[i - 1] == "_":
                # 같은 자리에 들어가 본 끝부분들 중 이 단어 소리에 맞는 것
                import language_learning as ll
                same_slot = {p2.split()[i] for p2 in f.values if isinstance(p2, str)
                             and len(p2.split()) == len(parts) and p2.split()[i].startswith("~")
                             and p2.split()[:i] == parts[:i] and p2.split()[i + 1:] == parts[i + 1:]}
                snd = self._speech.after_sound.get(ll._has_batchim(word), {})
                # 이 단어 소리 뒤에 붙는 걸 들은 만큼, 같으면 고른 틀 자신의 끝부분(아무렇게나 고르지 않게)
                out.append(max(sorted(same_slot or {part}), key=lambda x: (snd.get(x, 0), x == part)))
            else:
                out.append(part)
        import language_learning as ll
        return ll.SpeechLearner.render(out), frame

    def _hear_utterance(self, text, source, env=None):
        """사람 말을 듣는다: 조각으로 나누고, 틀을 알아보고, 할 일을 고른다(배운 만큼)."""
        m, f = self._language()
        m.observe(text)
        m.add_names(self._seen_names())             # 겪어서 아는 이름은 통째로 알아듣는다
        segs = m.segments(text)
        f.observe_utterance(segs)
        # 부탁·질문 말투는 말 틀로 배운다. 무엇을 설명하는 말(문장 짓기)은 읽은 글·들은 설명에서만.
        # 받침 소리 뒤 끝부분은 어디서 들었든 같은 소리 규칙이라 사람 말에서도 배운다.
        self._speech.observe_sounds(segs)
        told = self._told_about(segs, text, source)
        if told is not None:
            f.learn_telling(text)                      # 이렇게 알려 주는구나(말끝을 겪음)
            # 방금 그 사람에게 이것에 대해 대답했는데(모른다고 했거나 틀렸거나) 그 사람이 이어서 이것을 넣어 말한다:
            # 알려 주는(고쳐 주는) 말로 듣고 기억한다 — 아이는 모른다고 하면 어른이 해 주는 설명으로, 틀리면 어른이
            # 고쳐 말해 준 것으로 배운다(Harris·Koenig 2006, Chouinard·Clark 2003). 전에는 사람이 채팅으로 '몰라' 뒤에
            # '고양이는 귀여운 동물이야' 하고 알려 주면 새 부탁으로 듣고 찾으러 가서, 들은 말은 남지 않았다.
            said = self._without_reaction(text)
            self._hear_teaching({"word": told, "text": said}, source)
            return {"say": "…", "source": "👂 알려 준 걸 들음(기억함)",
                    "mind": f"'{told}'에 대해 이어서 한 말 → 알려 주는 말로 듣고 기억: {said[:40]}"}
        env_ = env if env is not None else getattr(self, "_env", None)
        things = set(getattr(self, "read_pages", {}) or {}) | set(getattr(getattr(env_, "source", None), "vocab", ()) or ())
        g = self.current_goal or {}
        pend_ = getattr(self, "pending_utterance", None) or {}
        # 내 반응을 기다리는 그 사람이 또 말했다: 그 말이 들어 있으면 하던 이야기(그 말에 대한 말)로 듣고, 아니면 지금
        # 같이 보고 있는 것의 이름을 먼저 본다 — 아이는 같이 하던 일에 비춰 어른이 무엇을 말하는지 가린다
        # (Tomasello & Akhtar 1995). 전에는 '시계 검색해 봐'에서 '검색'을 할 말로 잡아 하던 일을 버렸다.
        waiting = bool(pend_.get("word") and pend_.get("source") == source and source in self.PERSON_SOURCES)
        if waiting and pend_["word"] in segs:
            word = pend_["word"]
        else:
            word = None
            if waiting:
                view = self._in_view(env_)
                stems = view | {n.rsplit(".", 1)[0] for n in view if n and "." in n}
                shown = [s_ for s_ in segs if not s_.startswith("~") and s_ in stems]
                if shown:
                    word = f.content_word(shown, self._known_words(), things)
            if word is None:
                word = f.content_word(segs, self._known_words(), things)
        if word is None:
            return {"say": "…", "source": "못 알아들음", "mind": "말 조각이 없음"}
        carried = f.carried
        frame = f.frame_of(segs, word)
        for d_ in (pend_, g):
            # 같은 말을 새로 나눠 들었다(끝부분을 알게 됨): 기다리던 말·하던 일도 지금 말투로 알아본다
            if isinstance(d_.get("frame"), str) and f.current(d_["frame"]) != d_["frame"]:
                d_["frame"] = f.current(d_["frame"])
        if f.carried != carried:
            self._clog(f"🔤 같은 말을 새로 나눠 들음: '{f.carries[-1][0]}' → '{frame}' (전에 겪은 것 이어받음)")
        self._person_here(self.lived, [word])
        # 하던 일을 시킨 그 사람이 한 말일 때만 그 일을 돕는 말로 듣는다(다른 사람의 말은 그 사람의 새 말)
        on_task = (g.get("from") in self.PERSON_SOURCES and g.get("word") and g.get("frame")
                   and g.get("from") == source
                   and pend_.get("frame") == g.get("frame") and pend_.get("word") == g.get("word"))
        if on_task and (word, frame) != (g["word"], g["frame"]):
            good, bad = f.evidence(frame, "find")
            asks_for = good >= 3 and good >= 0.6 * (good + bad)     # 이 말투는 '찾아 달라'는 말로 겪어 왔다
            ga, ba = f.evidence(frame, "answer")
            asks_answer = ga >= 2 and ga >= 0.6 * (ga + ba)         # 이 말투는 묻는 말로 겪어 왔다(대답한 게 맞았음)
            if not asks_answer and (word == g["word"] or (word in self._in_view(env_) and not asks_for)):
                # 사람이 부탁한 걸 하는 중에 그 사람이 그 일이나 같이 보고 있는 것을 말했다:
                # 하던 일을 돕는 말로 듣는다(하던 일은 그대로 — 같이 하는 일 중의 말은 그 일에 대한 말).
                # 묻는 말로 겪어 온 말투('_ 뭐야')면 하던 일 중이라도 물음으로 듣고 아래에서 대답한다 — 전에는 사람이
                # 채팅으로 '고양이 뭐야?' 하고 물어도 고양이를 찾던 중이면 찾기를 돕는 말로만 들었다.
                return self._hear_step(text, word, frame)
        elif waiting and word == pend_["word"] and frame != pend_.get("frame"):
            # 그냥 뒀거나 하던 일이 끊겼는데 그 사람이 같은 것을 다른 말로 또 했다: 앞 말에 대한 덧말
            return self._hear_again(text, word, frame, source, env)
        if (source in self.PERSON_SOURCES and not str(text or "").rstrip().endswith("?")
                and f.sounds_like_telling(text, frame)
                and any(s_ != word and not s_.startswith("~") and not f.reaction_word(s_) for s_ in segs)):
            # 묻지 않았는데 무엇에 대해 말한다: 처음 듣는 말투지만 말끝이 알려 줄 때 늘 듣던 것('X는 …이야')이다 —
            # 알려 주는 말로 듣고 기억한다. 아이는 어른이 해 주는 말로 직접 못 본 것도 배운다(Harris·Koenig 2006);
            # 어떤 말이 알려 주는 말인지는 어른이 설명해 줄 때 듣던 말끝으로 안다(모른다고 한 뒤 알려 준 말에서 겪음).
            # 전에는 묻지 않고 'X는 …야'라고 알려 주면 새 부탁·물음으로 듣고 찾으러 가거나 '몰라'라고 했다.
            said = self._without_reaction(text)
            self._hear_teaching({"word": word, "text": said}, source)
            self._person_here(self.lived, [word])
            st_ = self._steps()
            st_["told_unasked"] = st_.get("told_unasked", 0) + 1
            return {"say": "…", "source": "👂 알려 준 걸 들음(기억함)",
                    "mind": f"묻지 않았는데 '{word}'에 대해 알려 주는 말로 들림(말끝) → 들은 말로 기억: {said[:40]}"}
        old = getattr(self, "pending_utterance", None) or {}
        if old:
            f.update(old["frame"], old["option"], False, self.lived)   # 새 말이 오면 앞의 건 끝
        option = f.choose(frame)
        self._wonder(word)
        self.pending_utterance = {"frame": frame, "word": word, "option": option,
                                  "tick": self.lived, "text": text, "source": source}
        belief = f.belief(frame)
        mind = (f"틀 '{frame}' → {self._OPT_KO[option]} "
                f"(지금까지 배운 것: 찾기 {belief['find']:.2f} / 대답 {belief['answer']:.2f})")
        reply, where = "…", "그냥 들음"
        if option == "find":
            if (self.current_goal or {}).get("word") not in (None, word):
                self._finish_goal(False, "새 말로 바뀜")
            self.current_goal = {"word": word, "since": self.lived, "from": source, "frame": frame}
            reply, where = word, "찾아볼 것으로 받아들임"
        elif option == "answer":
            reply, where = self._say_answer(word, env, source)
        self._clog(f"🗣 '{text}' → {self._OPT_KO[option]}" + (f": {str(reply)[:30]}" if option == "answer" else ""))
        return {"say": reply, "source": where, "mind": mind}

    def _say_answer(self, word, env, source, why="물어서 대답"):
        """물은 말에 대답한다(아는 느낌을 거쳐). 친구가 물었으면 친구에게. '몰라'라고 했으면 몰랐던 것으로 남겨
        나중에 스스로 알아낸다."""
        reply, where = self._answer_text(word)
        reply, where, know = self._know_check(word, reply, where)
        reply = self._fit_answer(word, reply)
        if know:
            self.pending_utterance["know"] = know
        if str(reply).strip(" ?") == "몰라":
            self._note_gap(word, source)
        # 누구에게 무엇에 대해 방금 대답했나: 그 사람이 이어서 그것에 대해 하는 말은 알려 주는 말로 듣는다(_told_about)
        self._answered_about = {"word": word, "source": source, "tick": self.lived,
                                "frame": (getattr(self, "pending_utterance", None) or {}).get("frame")}
        self._spoke("answer", reply)
        if env is not None:
            self._say(env, reply, to=source if source == "친구" else None, who=source, why=why)
        return reply, where

    def _told_about(self, segs, text, source):
        """방금 그 사람에게 무엇에 대해 대답했다(모른다고 했거나 대답했다): 그 사람의 다음 말 한 번만 보고(대화는 주고받기),
        그 말에 그것이 들어 있고, 묻는 말(올라가는 말끝 '?')이 아니고, 같은 걸 또 묻는 말투도, 해 보고 반응을 겪어 온
        말투(부탁·물음)도 아니면 그것을 알려 주는 말이다. 그것을 돌려주고, 아니면 None."""
        a = getattr(self, "_answered_about", None)
        if not a or a.get("source") != source or source not in self.PERSON_SOURCES:
            return None
        self._answered_about = None
        w = a.get("word")
        if not w or self.lived - a.get("tick", self.lived) > self.UTTERANCE_PATIENCE:
            return None
        if w not in segs:
            # 아직 끝부분을 못 나눠 '고양이는'을 한 덩어리로 들었어도, 앞이 방금 말한 그것이면 그것에 끝부분이 붙은 것
            at = next((i for i, s in enumerate(segs) if s.startswith(w) and 0 < len(s) - len(w) <= 3), None)
            if at is None:
                return None
            segs = segs[:at] + [w, "~" + segs[at][len(w):]] + segs[at + 1:]
        if str(text or "").rstrip().endswith("?"):
            return None
        f = self._language()[1]
        frame = f.frame_of(segs, a["word"])
        if frame == f.current(a.get("frame")) or f.experienced(frame):
            # 같은 걸 또 묻거나, 해 보고 반응을 겪어 온 말투(부탁·물음처럼 늘 듣는 말 — 먼저 해 본 판은 시뮬 사람이 '주사위
            # 켜줘'에 대답한 바로 뒤 '주사위 실행해줘'를 알려 주는 말로 들어서 부탁을 놓쳤다)
            return None
        return a["word"]

    def _without_reaction(self, text):
        """말 앞의 반응 말('아니야,' '맞아,' — 좋음·아님과 늘 같이 들은 말)을 뺀 나머지: 알려 준 말만 기억하려고."""
        m, f = self._language()
        toks = str(text or "").split()
        while len(toks) > 1:
            parts = [s for s in m.segments(toks[0]) if not s.startswith("~")]
            if parts and all(f.reaction_word(p) for p in parts):
                toks = toks[1:]
            else:
                break
        return " ".join(toks).strip(" ,")

    def _hear_again(self, text, word, frame, source, env):
        """내 반응을 기다리는 사람이 같은 것을 다른 말로 또 했다(그냥 뒀거나 하던 일이 끊긴 뒤): 앞 말에 대한 덧말로 듣고,
        다시 말해 준 말투로 무엇을 바라는지 다시 골라 본다. 찾으러 가면 덧말은 하던 일을 돕는 말로 — 무엇이 맞았는지는
        앞 말(처음 부탁한 말투)로 배운다. 전에는 덧말마다 새 말로 들어서 앞 말을 '틀림'으로 끝내고 다시 골랐다."""
        m, f = self._language()
        pend = self.pending_utterance
        option = f.choose(frame)
        st = self._steps()
        st["again"] = st.get("again", 0) + 1
        if option == "find":
            pend["option"] = "find"
            if (self.current_goal or {}).get("word") not in (None, word):
                self._finish_goal(False, "새 말로 바뀜")
            self.current_goal = {"word": word, "since": self.lived, "from": source, "frame": pend["frame"]}
            self._clog(f"🔁 '{text}' — 앞 말('{pend.get('text')}')에 대한 덧말 → 찾으러 감")
            return self._hear_step(text, word, frame)
        if option == "answer":
            pend["option"] = "answer"
            reply, where = self._say_answer(word, env, source)
            self._clog(f"🔁 '{text}' — 앞 말에 대한 덧말 → 대답: {str(reply)[:30]}")
            return {"say": reply, "source": where, "mind": f"앞 말('{pend.get('text')}')에 대한 덧말 → 대답"}
        self._clog(f"🔁 '{text}' — 앞 말에 대한 덧말 → 그냥 둠")
        return {"say": "…", "source": "그냥 들음(앞 말에 대한 덧말)", "mind": "앞 말에 대한 덧말"}

    # ───────────── 여러 길 연습(이것저것 해 보며 넘어지기) ─────────────
    VARY_PROB = 0.3          # 스스로 정한 일은 이 확률로 늘 하던 길 말고 다른 길로 해 본다
    WAY_FAIL_SWITCH = 2      # 한 가지 일에서 같은 길이 이만큼 막히면(결과 없음) 그 일은 다른 길로
    VARY_SOURCES = ("self", "retry", "hypothesis", "recall")    # 스스로 정한 일(사람 부탁은 늘 하던 대로)
    WAY_KEYS = ("search", "home")                               # 길을 가르는 행동: 찾기로 갔나, 처음 화면에서 갔나

    def _practice(self):
        st = getattr(self, "practice_state", None)
        if not isinstance(st, dict) or "ways" not in st:
            st = self.practice_state = {"ways": {}, "varied": [0, 0], "usual": [0, 0], "log": []}
        return st

    @staticmethod
    def _way_of(methods):
        """해낸 길: 찾기를 썼으면 '찾기', 아니고 처음 화면을 썼으면 '처음 화면', 둘 다 아니면 '이어진 글'(누르며 감)."""
        m = methods or {}
        if m.get("search"):
            return "search"
        if m.get("home"):
            return "home"
        return "links"

    def _habit(self):
        """늘 하던 길: 가장 많이 해낸 길(두 번 넘게 해낸 것만)."""
        ways = self._practice()["ways"]
        best = max(ways.items(), key=lambda kv: kv[1][0], default=(None, [0, 0]))
        return best[0] if best[1][0] >= 2 else None

    def _vary_way(self, g):
        """스스로 정한 일을 시작할 때 한 번 정한다: 가끔은 늘 하던 길(그 길의 행동)을 안 쓰고 해 본다
        (아기는 걸음마를 늘 같은 길로 익히지 않고, 여러 곳에서 넘어지며 익힌다 — Adolph 2012)."""
        if not isinstance(g, dict) or not g.get("word"):
            return ()
        if "vary" not in g:
            habit = self._habit()
            g["vary"] = bool(g.get("from") in self.VARY_SOURCES and habit in self.WAY_KEYS
                             and random.random() < self.VARY_PROB)
            if g["vary"]:
                g["avoid"] = [habit]
                self._clog(f"🔀 '{g['word']}': 늘 하던 길({self._WAY_KO[habit]}) 말고 다른 길로 해 봄")
        return tuple(g.get("avoid") or ())

    _WAY_KO = {"search": "찾기", "home": "처음 화면", "links": "이어진 글 누르기"}
    STUCK_AFTER = 4          # 부탁받은 걸 찾다가 이만큼 걸음째 화면이 하나도 안 바뀌면 늘 하던 길로 다시 시작(정해 둔 값)
    ASK_HELP_MAX = 2         # 부탁받은 일 하나에 도와 달라고 하는 건 이만큼까지(정해 둔 값)
    ASK_HELP_GAP = 5         # 도와 달라고 한 뒤 이만큼 걸음은 다시 안 함(정해 둔 값)
    ASK_HELP_WAIT = 3        # 도와 달라고 하고 이만큼 걸음 안에 하던 일을 돕는 말이 없으면 대답 없던 것으로
    LOOP_AFTER = 2           # 이번 일에서 같은 고르는 자리에 이만큼째 와 있으면 전에 고른 게 아니었던 것(정해 둔 값)

    def _looping(self, env, sg):
        """이번 일에서 지금 화면에 두 번째(넘게) 와 있다 — 찾던 걸 아직 못 해내고 같은 길로 되돌아옴."""
        return (sg.get("visits") or {}).get(self._node_of(env.screen), 0) >= self.LOOP_AFTER

    @staticmethod
    def _at_choice(env, sg):
        """찾던 이름이 지금 화면(찾기 결과·폴더·처음 화면)에 누를 수 있게 보인다 — 어느 것을 누를지 고르는 자리."""
        word = (sg or {}).get("word")
        if not word or env.screen.kind not in ("results", "folder", "home"):
            return False
        names = [n for n in (env.screen.resolve(x) for x in env.screen.visible()) if n]
        return any(n == word or n.rsplit(".", 1)[0] == word for n in names)

    def _asks(self):
        st = getattr(self, "ask_help_state", None)
        if not isinstance(st, dict) or "asked" not in st:
            st = self.ask_help_state = {"asked": 0, "helped": 0, "unanswered": 0, "done_after": 0, "not_after": 0,
                                        "pending": None, "log": []}
        return st

    def _may_ask_help(self, sg, habit_ok):
        """막혔다(계획도·눈앞에도·머릿속 지도에도 없고 몇 걸음째 그대로): 부탁한 사람에게 도와 달라고 할까.
        늘 하던 길이 있으면 그걸로 먼저 다시 해 보고, 그래도 또 막혔을 때. 그 사람이 곁에 있을 때만, 한 일에 두 번까지.
        도와 달라고 했을 때 도와준 적이 있는 만큼 한다(처음엔 한다 — 대답이 없던 일이 쌓이면 덜 함)."""
        if sg.get("from") not in self.PERSON_SOURCES or not self._mind().get("present", True):
            return False
        if habit_ok and not sg.get("restarts"):
            return False
        if sg.get("asked_help", 0) >= self.ASK_HELP_MAX or self.lived - sg.get("asked_tick", -99) < self.ASK_HELP_GAP:
            return False
        st = self._asks()
        return random.random() < (1 + st["helped"]) / (1 + st["helped"] + st["unanswered"])

    def _ask_help(self, env, sg):
        """부탁받은 그것을 되묻는다('시계?') — 한 낱말 시기의 아이가 올려 말하며 묻듯이."""
        text = f"{sg['word']}?"
        before = getattr(self, "_spoke_tick", None)
        if before is not None and before == getattr(self, "_asked_tick", None):
            before = getattr(self, "_spoke_before_ask", None)
        self._say(env, text, who=sg.get("from"), why="하던 일에서 막혀 도와 달라고 물어봄")
        self._spoke_before_ask, self._asked_tick = before, self.lived
        sg["asked_help"] = sg.get("asked_help", 0) + 1
        sg["asked_tick"] = self.lived
        st = self._asks()
        st["asked"] += 1
        st["pending"] = {"tick": self.lived, "word": sg["word"]}
        self._clog(f"🙋 '{sg['word']}': 어디로 가야 할지 모르겠어서 부탁한 사람에게 물어봄 — '{text}'")

    def _ask_answered(self):
        """도와 달라고 한 뒤 하던 일을 돕는 말을 들었다: 물어보니 도와줬다."""
        st = self._asks()
        pend = st.get("pending")
        if pend and self.lived - pend["tick"] <= self.ASK_HELP_WAIT:
            st["pending"] = None
            st["helped"] += 1
            st["log"] = (st["log"] + [{"걸음": self.lived, "물은 것": pend["word"], "도와줌": True}])[-20:]

    def _ask_tick(self):
        """도와 달라고 했는데 기다려도 돕는 말이 없다: 다음엔 덜 물어본다."""
        st = self._asks()
        pend = st.get("pending")
        if pend and self.lived - pend["tick"] > self.ASK_HELP_WAIT:
            st["pending"] = None
            st["unanswered"] += 1
            st["log"] = (st["log"] + [{"걸음": self.lived, "물은 것": pend["word"], "도와줌": False}])[-20:]
            self._clog(f"🙋 '{pend['word']}' 물어봤는데 돕는 말이 없었음 → 다음엔 덜 물어봄")

    def _ask_view(self):
        st = self._asks()
        return {"도와 달라고 한 수": st["asked"], "도와준 수": st["helped"], "대답 없던 수": st["unanswered"],
                "물어본 일 중 해낸 것": st["done_after"], "물어본 일 중 못 한 것": st["not_after"],
                "최근": list(st["log"][-6:])}

    def _note_way(self, g, found):
        st = self._practice()
        way = self._way_of(g.get("methods"))
        row = st["ways"].setdefault(way, [0, 0])
        row[0] += bool(found)
        row[1] += 1
        if g.get("switched"):
            sw = st.setdefault("switched", [0, 0])         # 막혀서 다른 길로 바꾼 일
            sw[0] += bool(found)
            sw[1] += 1
        if g.get("from") in self.VARY_SOURCES:
            k = "varied" if g.get("vary") else "usual"
            st[k][0] += bool(found)
            st[k][1] += 1
            if g.get("vary"):
                st["log"] = (st["log"] + [{"tick": self.lived, "목표": g["word"], "안 쓴 길": [self._WAY_KO.get(a, a) for a in g.get("avoid") or []],
                                           "간 길": self._WAY_KO.get(way, way), "해냄": bool(found),
                                           "걸음": self.lived - (g.get("since") or self.lived)}])[-30:]

    def _practice_view(self):
        st = self._practice()
        return {"길마다 [해냄, 해 봄]": {self._WAY_KO.get(k, k): v for k, v in st["ways"].items()},
                "막혀서 늘 하던 길로 다시 시작한 수": st.get("restarts", 0),
                "늘 하던 길": self._WAY_KO.get(self._habit()) if self._habit() else None,
                "다른 길로 해 봄 [해냄, 해 봄]": st["varied"], "늘 하던 대로 [해냄, 해 봄]": st["usual"],
                "막혀서 다른 길로 바꿈 [해냄, 해 봄]": st.get("switched", [0, 0]),
                "최근 다른 길": list(st["log"][-6:])}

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

    GIST_WORDS = 4           # 요지로 남기는 말 수(정해 둔 값)
    GIST_BELOW = 0.7         # 기억이 이만큼 아래로 흐려지면 읽은 그대로는 못 떠올리고 요지만(아는 느낌의 '흐림'과 같은 선)

    def _make_gist(self, title, text):
        """읽은 글의 요지: 글의 내용 말 중 아는 말(사전·읽은 것·본 이름)을 차례대로 몇 개, 마지막 내용 말(무엇인지 — 우리말
        뜻풀이는 '…하는 기계'처럼 끝에 온다)은 꼭. 사람은 읽은 글의 문장 모양은 금방 잊고 뜻은 오래 기억한다(Sachs 1967)."""
        m = self._language()[0]
        content = []
        for s_ in m.segments(text or ""):
            s_ = s_.strip(" .,!?\"'()[]…·:;")
            if not s_ or s_.startswith("~") or s_ == title or s_ in content or not re.search(r"[가-힣A-Za-z0-9]", s_):
                continue
            content.append(s_)
        if not content:
            return []
        known = set(m.prior) | set(m.names) | set(getattr(self, "read_pages", {}) or {})

        def as_known(c):
            """아는 말이면 그대로, 아는 말로 시작하면(토씨를 아직 못 떼어 낸 '시간을') 그 아는 말(두 글자 넘는 것)."""
            if c in known:
                return c
            return next((c[:k] for k in range(len(c) - 1, 1, -1) if c[:k] in known), None)

        head = as_known(content[-1]) or content[-1]
        keep = []
        for c in content[:-1]:
            k = as_known(c)
            if k and k not in keep and k != head and k != title:
                keep.append(k)
        return keep[:self.GIST_WORDS - 1] + [head]

    def _recall_text(self, word):
        """읽은 걸 떠올림: 기억이 또렷하면 읽은 그대로, 흐려졌으면 요지만(다시 읽으면 또렷해짐). 원문은 평생 기억에
        그대로 있다 — 머릿속에서 떠오르는 게 요지뿐인 것."""
        page = (getattr(self, "read_pages", {}) or {}).get(word) or {}
        text = page.get("text") or ""
        rp = self._recall()
        r = rp.retention(word, self.lived) if word in rp.items else 1.0
        if r >= self.GIST_BELOW or not text:
            return text, False
        gist = page.get("gist")
        if gist is None:
            gist = page["gist"] = self._make_gist(word, text)
        return (" ".join(gist) if gist else text), bool(gist)

    def _known_word_count(self):
        """아는 낱말: 직접 읽은 것 + 사람에게 뜻을 들은 것('몰라' 빼고)."""
        known = set(getattr(self, "read_pages", {}) or {})
        for w, v in (getattr(self, "heard_answers", {}) or {}).items():
            if any(a.get("text") not in (None, "몰라", "응?") for a in v):
                known.add(w)
        return len(known)

    def _understood_frames(self):
        """알아듣는 말투: 찾아 주기·대답하기 중 하나를 세 번 넘게 해서 대부분 좋아한 말투(겪은 것만)."""
        try:
            f = self._language()[1]
        except Exception:
            return 0
        n = 0
        for frame, v in list(f.values.items()):
            if not isinstance(frame, str) or "_" not in frame.split():
                continue
            for o in ("find", "answer"):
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

    # ───────────── 남의 마음(사람은 자기가 본 대로 안다) ─────────────
    def _mind(self):
        st = getattr(self, "mind_state", None)
        if not isinstance(st, dict) or "stats" not in st:
            st = self.mind_state = {"present": True, "moves": [], "pending": None, "told": 0, "thanked": 0,
                                    "knew": 0, "silent": 0, "log": [],
                                    # 옮겨진 걸 말해 주면 쓸모 있었나: 사람이 같이 봤을 때 / 자리에 없어서 못 봤을 때
                                    "stats": {"saw": [2, 2], "unseen": [2, 2]}}
        st.setdefault("silent", 0)
        return st

    def _person_left(self, away, env, tick):
        """사람이 자리를 비웠다/돌아왔다(보는 것)."""
        self._mind()["present"] = not away

    def _see_move(self, mv, env, tick):
        """누가 파일을 옮기는 걸 봤다. 그때 사람이 자리에 있었으면 사람도 봤고, 없었으면 사람은 모른다."""
        st = self._mind()
        name = mv.get("moved") or ""
        thing = name.rsplit(".", 1)[0]
        cat = "saw" if st["present"] else "unseen"
        was = mv.get("from")                          # 사람이 마지막으로 안 자리
        for old in st["moves"]:
            if old["thing"] == thing and not old.get("old"):
                old["old"] = True                     # 또 옮겨졌다: 앞의 건 이제 맞지 않음
                if old["cat"] == "unseen" and not old.get("told"):
                    was = old.get("was") or old["from"]
        rec = {"thing": thing, "name": name, "from": mv.get("from"), "to": mv.get("to"), "was": was,
               "tick": tick, "cat": cat, "told": None}
        st["moves"] = (st["moves"] + [rec])[-20:]
        self._clog(f"👀 '{name}'이(가) {rec['from']} → {rec['to']}로 옮겨짐"
                   + (" (사람도 봄)" if cat == "saw" else " (사람은 자리에 없어서 못 봄)"))

    def _maybe_tell_move(self, rec, env, tick):
        """옮겨진 걸 말해 줄까: 겪어 보니 그런 때(사람이 같이 봤을 때/못 봤을 때) 말해 준 게 쓸모 있었으면.
        처음엔 둘 다 말한다(자기가 아는 걸 남도 모를 거라고 여김) — 사람의 대답을 겪으며 가려 말하게 된다."""
        st = self._mind()
        a, b = st["stats"][rec["cat"]]
        if a / (a + b) < 0.5:
            skip = st.setdefault("skipped", {})
            skip[rec["cat"]] = skip.get(rec["cat"], 0) + 1
        if a / (a + b) < 0.5 and st["skipped"][rec["cat"]] % 5:
            # (그래도 다섯 번에 한 번은 다시 말해 봄 — 한두 번 겪은 걸로 아주 굳지 않게)
            rec["told"] = False
            st["silent"] += 1
            self._clog(f"🤔 '{rec['thing']}' 옮겨진 거 — 사람이 " + ("같이 봤으니" if rec["cat"] == "saw" else "모를 텐데도")
                       + " 말 안 함(겪어 보니 그럴 땐 말해도 소용없었음)")
            return False
        k = self._speak_cap("tell")
        text = rec["to"] if k == 1 else f"{rec['thing']} {rec['to']}"    # 한 낱말일 땐 새 자리만
        self._say(env, text, who=getattr(env.person, "kind", None), why="옮겨진 걸 알려 줌")
        self._spoke("tell", text)
        rec["told"] = tick
        st["pending"] = rec
        st["told"] += 1
        self._clog(f"🗣 '{text}' — {rec['thing']}이(가) 옮겨진 걸 알려 줌"
                   + ("(사람이 없을 때 옮겨져서 모를 거라)" if rec["cat"] == "unseen" else ""))
        return True

    def _mind_step(self, env, tick):
        """걸음마다: 말해 준 것의 대답이 너무 늦으면 접는다. 사람이 곁에 있고, 이번 걸음에 내가 아직 말하지 않았고,
        다른 걸 알려 주고 대답을 기다리는 중도 부탁받은 일을 하는 중도 아니면, 아직 안 알려 준 옮겨진 것 하나를
        알려 줄지 정한다. 사람이 막 연 폴더에 있던 것이 먼저 — 옛 자리를 여는 건 거기서 그걸 찾는 것이라
        (18개월 아이도 남이 옛 자리를 열면 진짜 있는 곳으로 데려간다 — Buttelmann·Carpenter·Tomasello 2009)."""
        st = self._mind()
        steps = getattr(env, "person_steps", None) or getattr(env, "person_seen", None) or []
        opened = {s.get("word") for s in steps if isinstance(s, dict) and s.get("as") == "follow"}
        rec = st.get("pending")
        if rec and tick > (rec.get("told") or tick) and rec.get("was") in opened:
            # 말해 줬는데도 사람이 그 옛 자리를 또 연다 → 찾는 건 그게 아니었다(같은 곳에서 옮겨진 다른 것): 다음 걸로
            st["pending"] = None
            rec["miss"] = True
            self._clog(f"🔁 '{rec['thing']}' 자리를 말해 줬는데 사람이 또 '{rec['was']}'를 엶 → 찾는 게 그게 아님")
        elif rec and tick - (rec.get("told") or tick) > 4:
            st["pending"] = None
            st["stats"][rec["cat"]][1] += 1             # 대답이 없었다: 쓸모 있었는지 모름 → 아닌 쪽으로
            self._clog(f"⌛ '{rec['thing']}' 옮겨진 걸 알려 줬는데 대답 없음")
        if not st["present"] or st.get("pending") or getattr(self, "_spoke_tick", None) == self.lived:
            return
        if (getattr(env, "last_event", None) or {}).get("type") in ("thanks", "knew"):
            return                                       # 방금 대답을 들었다: 이번 걸음엔 더 말하지 않음
        w = self._helps().get("watch") or {}
        g = getattr(self, "current_goal", None) or {}
        if (w.get("told") and not w.get("judged")) or (g.get("from") in self.PERSON_SOURCES and g.get("frame")):
            return
        todo = [r for r in st["moves"] if r.get("told") is None and not r.get("old")]
        if not todo:
            return
        todo.sort(key=lambda r: (r.get("was") in opened, r["tick"]), reverse=True)
        if self._speak_cap("tell") == 1:
            # 한 낱말일 땐 '어디'만 말할 수 있다 — 사람이 옛 자리를 여는 걸 보고 무엇을 찾는지 알 때만 알려 줌
            # (12~18개월 아이도 찾는 사람에게 있는 곳을 가리켜 알려 준다 — Liszkowski 외 2006)
            todo = [r for r in todo if r.get("was") in opened]
        for r in todo:
            if self._maybe_tell_move(r, env, tick):
                return

    def _mind_reply(self, useful, text):
        """옮겨진 걸 말해 준 뒤 사람의 대답: 고마워(몰랐다) / 알아(이미 알았다)."""
        st = self._mind()
        rec = st.get("pending")
        if not rec:
            return
        st["pending"] = None
        self._speech_outcome(True, "tell")                 # 고마워든 '알아'든 내 말은 알아들음
        st["stats"][rec["cat"]][0 if useful else 1] += 1
        st["thanked" if useful else "knew"] += 1
        st["log"] = (st["log"] + [{"tick": self.lived, "옮겨진 것": rec["thing"],
                                    "사람이": "같이 봄" if rec["cat"] == "saw" else "못 봄",
                                    "대답": text}])[-20:]
        if useful:
            self._feel(self.EMO_TONE, "알려 줘서 고마워함")
        self._clog(("😊 " if useful else "😶 ") + f"'{text}' — 사람이 " + ("몰랐었다" if useful else "이미 알았다"))

    def _mind_view(self):
        st = self._mind()
        rate = lambda r: round(r[0] / (r[0] + r[1]), 2)
        return {"옮겨진 걸 알려 줌": st["told"], "고마워함(몰랐음)": st["thanked"], "알아(이미 앎)": st["knew"],
                "말 안 함(소용없을 것 같아서)": st["silent"],
                "말해 주면 쓸모 있었나": {"사람이 같이 봤을 때": rate(st["stats"]["saw"]),
                                     "사람이 못 봤을 때": rate(st["stats"]["unseen"])},
                "최근": list(st["log"][-6:])}

    # ───────────── 사람마다 아는 것 ─────────────
    PEOPLE_ASK_MIN = 0.3     # 그 사람이 알 것 같은 정도가 이만큼도 안 되면 묻지 않고 직접 찾음

    def _people(self):
        st = getattr(self, "people_state", None)
        if not isinstance(st, dict) or "who" not in st:
            st = self.people_state = {"who": {}, "here": {}, "asked_by": {}, "told": {}, "log": [],
                                      "asked_to": {}, "redirected": 0, "self_search": 0, "informed": 0}
        return st

    def _people_row(self, who):
        return self._people()["who"].setdefault(str(who), {"words": {}, "groups": {}, "all": [0, 0],
                                                           "verdicts": 0, "genuine": 0})

    def _group_id(self, word):
        try:
            gid, _g = self._concepts().group_of(word)
            return gid
        except Exception:
            return None

    def _note_knows(self, who, word, knew):
        """물었더니 그 사람이 알았다/몰랐다 — 그 말, 그 말이 든 무리(내가 묶은 것), 그 사람 전체로 셈."""
        if not who or not word:
            return
        row = self._people_row(who)
        i = 0 if knew else 1
        row["words"].setdefault(word, [0, 0])[i] += 1
        row["all"][i] += 1
        gid = self._group_id(word)
        if gid is not None:
            row["groups"].setdefault(str(gid), [0, 0])[i] += 1
        st = self._people()
        st["log"] = (st["log"] + [{"tick": self.lived, "누가": who, "말": word, "알았나": bool(knew)}])[-30:]

    def _knows_p(self, who, word):
        """그 사람이 그 말을 알 것 같은 정도(겪은 것으로): 알려 준 건 앎, 정말 몰라서 묻는 사람이 물었던 건 모름,
        그 말을 물어본 적 있으면 그때 대답, 아니면 그 말이 든 무리, 아니면 그 사람 전체."""
        st = self._people()
        row = self._people_row(who)
        if word in (st["told"].get(who) or {}):
            return 0.9
        if word in (st["asked_by"].get(who) or {}) and row.get("genuine", 0) > row.get("verdicts", 0):
            return 0.1
        rec = row["words"].get(word)
        if rec and sum(rec) > 0:
            return (rec[0] + 0.5) / (sum(rec) + 1)          # 그 말을 물어본 적 있으면 그때 대답이 가장 큼('몰라' 한 번이면 다시 안 물음)
        rec = row["groups"].get(str(self._group_id(word)))
        if rec and sum(rec) > 0:
            return (rec[0] + 1) / (sum(rec) + 2)
        a, b = row["all"]
        return (a + 1) / (a + b + 2)

    def _main_kind(self, env):
        return getattr(getattr(env, "person", None), "kind", None)

    def _ask_who(self, w, action):
        """물으려 할 때: 지금 곁에 있는 사람 중 그 말을 알 것 같은 사람에게. 아무도 없거나 다 모를 것 같으면 직접 찾는다
        (아이도 누가 무엇을 잘 아는지 가려 묻는다 — Koenig & Harris 2005, Lutz & Keil 2002)."""
        word = getattr(w, "focus", None)
        if action != "ask" or not word:
            return action
        st = self._people()
        main = self._main_kind(w)
        cands = []
        if self._mind()["present"]:
            cands.append(main)
        if st["here"].get("친구"):
            cands.append("친구")
        if not cands:
            st["self_search"] += 1
            self._clog(f"🔎 '{word}' — 물을 사람이 없어 직접 찾음")
            return "search"
        ps = {who: self._knows_p(who, word) for who in cands}
        best = max(cands, key=lambda c: (ps[c], c == main))
        if ps[best] < self.PEOPLE_ASK_MIN:
            st["self_search"] += 1
            self._clog(f"🔎 '{word}' — 곁에 있는 사람이 모를 것 같아 직접 찾음({', '.join(f'{c} {ps[c]:.0%}' for c in cands)})")
            return "search"
        if best != main:
            st["redirected"] += 1
            self._clog(f"🙋 '{word}' — {best}에게 물음({', '.join(f'{c} {ps[c]:.0%}' for c in cands)})")
        w.ask_to = "친구" if best == "친구" else None
        st["asked_to"][str(best)] = st["asked_to"].get(str(best), 0) + 1
        return action

    def _friend_heard(self, ev, env, tick):
        """친구가 한 일: 오고 감, 물음(정말 몰라서 묻나는 대답한 뒤 반응으로 앎), 알게 됨·몰라서 그만둠."""
        st = self._people()
        what = ev.get("what")
        if what == "came":
            st["here"]["친구"] = True
            self._clog("👋 친구가 왔다")
        elif what == "left":
            st["here"]["친구"] = False
            self._clog("👋 친구가 갔다")
        elif ev.get("type") == "utter":
            # 친구의 물음은 친구에게 대답할 일 — 엄마(늘 곁에 있는 사람)가 시킨 일과 그 반응을 기다리는 건 그대로 둔다
            st["here"]["친구"] = True
            mom_pend = getattr(self, "pending_utterance", None) or {}
            mom_goal = getattr(self, "current_goal", None) or {}
            busy = mom_goal.get("from") in self.PERSON_SOURCES and mom_goal.get("word")
            self.pending_utterance = {}
            if busy:
                self.current_goal = None
            self._hear_utterance(ev.get("text") or "", "친구", env)
            fp = getattr(self, "pending_utterance", None) or {}
            st["_friend_pend"] = dict(fp) if fp.get("source") == "친구" else None
            self.pending_utterance = mom_pend
            if busy:
                if (self.current_goal or {}).get("from") == "친구":
                    self._clog("🙏 엄마가 시킨 일을 하는 중이라 친구가 물은 걸 찾으러 가지는 않음")
                self.current_goal = mom_goal
            if fp.get("source") == "친구" and fp.get("word"):
                st["asked_by"].setdefault("친구", {})[fp["word"]] = tick
        elif what in ("learned", "dunno", "gaveup"):
            word = ev.get("word")
            row = self._people_row("친구")
            fp = st.pop("_friend_pend", None) or {}
            if fp.get("frame") and what != "gaveup":
                self._language()[1].update(fp["frame"], fp["option"], True, self.lived)   # 대답하길 바랐고 대답함
            if what == "learned":
                self._speech_outcome(True, "answer")         # 친구가 내 말을 알아들었다
                row["genuine"] = row.get("genuine", 0) + 1   # 내 말을 듣고 알게 됐다 — 정말 몰라서 물었던 것
                st["told"].setdefault("친구", {})[word] = tick
                if st.pop("_informing", None) == word:
                    st["informed"] += 1
                self._feel(self.EMO_TONE, "알려 줘서 고마워함")
            self._clog(f"👂 친구: {ev.get('text')}")

    def _people_step(self, env, tick):
        """친구가 정말 몰라서 물었는데 그땐 몰랐던 걸 이제 알면(읽었으면), 친구가 와 있을 때 알려 준다."""
        st = self._people()
        if not st["here"].get("친구") or getattr(self, "_spoke_tick", None) == self.lived:
            return
        row = self._people_row("친구")
        if row.get("genuine", 0) <= row.get("verdicts", 0) or st.get("_informing"):
            return
        told = st["told"].get("친구") or {}
        for word in sorted(st["asked_by"].get("친구") or {}, key=lambda x: -st["asked_by"]["친구"][x]):
            page = self.read_pages.get(word)
            if word in told or not page or not page.get("text"):
                continue
            st["_informing"] = word
            self._say(env, f"{word} {self._recall_text(word)[0]}", to="친구")
            self._clog(f"🗣 친구가 물었던 '{word}' — 이제 알아서 알려 줌")
            return

    def _people_view(self):
        st = self._people()
        out = {}
        for who, row in st["who"].items():
            a, b = row["all"]
            out[who] = {"물어봄": a + b, "알았음": a, "몰랐음": b,
                        "그 사람의 물음": ("정말 몰라서 묻는 편" if row.get("genuine", 0) > row.get("verdicts", 0)
                                     else "알면서 떠보는 편" if row.get("verdicts", 0) else "아직 모름"),
                        "잘 아는 무리": sorted((g for g, r in row["groups"].items() if r[0] > r[1]), key=str)[:6],
                        "맞는 걸 보여 주면 반응까지 걸린 걸음(최근)": list(row.get("react") or []),
                        "이만큼 조용하면 아닌 걸로 봄": self._quiet_wait(who)}
        return {"사람": out, "누구에게 물었나": dict(st["asked_to"]), "아는 사람에게 돌려 물음": st["redirected"],
                "아무도 모를 것 같아 직접 찾음": st["self_search"], "나중에 알려 줌": st["informed"]}

    # ───────────── 말하기가 자라기(써 보며 늘기) ─────────────
    SPEAK_GROWS = True       # 끄면 늘 다 말함(다른 시험에서 말 길이를 따로 보지 않을 때)
    SPEAK_GROW_AFTER = 3     # 지금 길이로 한 말을 사람이 이만큼 알아들으면 한 낱말 더 길게(정해 둔 값)
    SPEAK_FULL = 6           # 한 번에 이만큼 말할 수 있게 되면 다 말함(정해 둔 값)
    SPEAK_WAIT = 3           # 말한 뒤 이만큼 걸음 안에 알아들은 반응이 없으면 못 알아들은 것으로 봄

    def _talk(self):
        st = getattr(self, "speech_state", None)
        if not isinstance(st, dict) or "len" not in st:
            st = self.speech_state = {"len": 1, "ok": 0, "more": {}, "last": None, "grew": [], "expanded": 0,
                                      "repairs": 0, "understood": 0, "log": []}
        return st

    def _speak_cap(self, kind):
        """지금 한 번에 말할 수 있는 낱말 수(None이면 다 말함). 이 일(kind)에서 못 알아들은 적이 있으면 그만큼 더 말해 봄."""
        if not self.SPEAK_GROWS:
            return None
        st = self._talk()
        n = st["len"] + st["more"].get(kind, 0)
        return None if n >= self.SPEAK_FULL else n

    def _fit_words(self, words, kind):
        """중요한 차례로 준 말들을 지금 말할 수 있는 만큼만."""
        k = self._speak_cap(kind)
        words = [x for x in words if x]
        return " ".join(words if k is None else words[:k])

    def _fit_answer(self, word, reply):
        """대답을 지금 말할 수 있는 만큼으로: 한 낱말일 땐 가장 뜻있는 말 하나(물은 말 말고 첫 내용 말), 두 낱말부터는
        물은 말 + 그 뒤 내용 말, 다 말할 수 있으면 그대로. 한 낱말 시기의 말은 어른 말에서 가장 뜻있는 말 하나다."""
        k = self._speak_cap("answer")
        text = str(reply or "")
        if k is None or text.strip(" ?") in ("몰라", "…", "응", ""):
            return text
        q = text.endswith("?")
        m = self._language()[0]
        content = []
        for s_ in m.segments(text.rstrip("?")):
            s_ = s_.strip(" .,!?\"'()[]…·:;")
            if not s_ or s_.startswith("~") or s_ in content or not re.search(r"[가-힣A-Za-z0-9]", s_):
                continue
            content.append(s_)
        others = [c for c in content if not c.startswith(word)]          # 물은 말(토씨 붙은 것 포함) 말고
        picked = (others[:1] or content[:1]) if k == 1 else ([word] + others[:k - 1])
        return (" ".join(picked) if picked else text) + ("?" if q else "")

    def _spoke(self, kind, text):
        """내용 있는 말을 했다: 사람이 알아들었나 보려고 적어 둠('몰라'·'…'는 빼고)."""
        if not self.SPEAK_GROWS or str(text or "").strip(" ?") in ("몰라", "…", "응", ""):
            return
        self._talk()["last"] = {"kind": kind, "n": len(str(text).split()), "tick": self.lived}

    def _speech_outcome(self, understood, kind=None):
        """방금 한 말을 사람이 알아들었나: 알아들었으면(좋아함·고마워함·'알아') 그 길이로 말하는 게 익고, 지금 할 수 있는
        만큼 길게 한 말이 여러 번 통하면 한 낱말 더 길게 말할 수 있게 된다(써 보며 늚). 못 알아들었으면 그 일엔 다음에 한
        낱말 더 말해 본다 — 아이도 상대가 못 알아들으면 말을 고쳐 더 해 준다(Golinkoff 1986)."""
        st = self._talk()
        last = st.get("last")
        if not last or (kind and last["kind"] != kind) or self.lived - last["tick"] > self.SPEAK_WAIT + 1:
            return
        st["last"] = None
        if understood:
            st["understood"] += 1
            if last["n"] >= st["len"]:
                self._speech_practice(f"{last['kind']} 알아들음")
        else:
            st["more"][last["kind"]] = min(self.SPEAK_FULL, st["more"].get(last["kind"], 0) + 1)
            st["repairs"] += 1
            self._clog(f"🗣 '{last['kind']}' 말을 못 알아들음 → 다음엔 한 낱말 더 말해 봄")

    def _speech_practice(self, why):
        st = self._talk()
        st["ok"] += 1
        if st["ok"] >= self.SPEAK_GROW_AFTER and st["len"] < self.SPEAK_FULL:
            st["len"] += 1
            st["ok"] = 0
            st["grew"] = (st["grew"] + [[self.lived, st["len"]]])[-10:]
            self._clog(f"🗣 한 번에 {st['len']}낱말까지 말할 수 있게 됨({why})")

    def _speech_tick(self):
        """말한 뒤 기다려도 알아들은 반응이 없으면 못 알아들은 것으로 본다(돕기·알려 주기)."""
        last = (getattr(self, "speech_state", None) or {}).get("last")
        if last and last["kind"] != "answer" and self.lived - last["tick"] > self.SPEAK_WAIT:
            self._speech_outcome(False)

    def _hear_expansion(self, word, text, who=None):
        """짧게 한 말을 사람이 길게 늘려 다시 말해 줌('맞아, 고래는 …'): 그 말을 듣고 배운다 — 어른이 아이의 짧은 말을
        늘려 다시 말해 주면 아이 말이 빨리 자란다(Brown & Bellugi 1964, Nelson 외 1973). 들은 뜻으로도 기억한다."""
        if not word or not text:
            return
        m, f = self._language()
        m.observe(text)
        for sent in re.split(r"[.!?]\s*", text):
            if sent.strip():
                self._speech.observe(m.segments(sent))
        self.heard_answers.setdefault(word, []).append({"text": text, "tick": self.lived, "from": who,
                                                         "expanded": True})
        st = self._talk()
        st["expanded"] += 1
        self._speech_practice("늘려 말해 준 걸 들음")
        self._clog(f"👂 '{word}' — 짧게 한 말을 사람이 늘려 말해 줌: {text[:40]}")

    def _speech_view(self):
        st = self._talk()
        return {"한 번에 말하는 낱말": st["len"] if st["len"] < self.SPEAK_FULL else "다 말함",
                "다음까지": f"알아들은 말 {st['ok']}/{self.SPEAK_GROW_AFTER}" if st["len"] < self.SPEAK_FULL else None,
                "못 알아들어서 더 말해 보는 일": dict(st["more"]), "고쳐 말한 수": st["repairs"],
                "알아들은 말": st["understood"], "사람이 늘려 말해 준 것": st["expanded"],
                "자란 때(걸음, 낱말 수)": list(st["grew"])}

    # ───────────── 아는 느낌(내가 아는지 모르는지 알기) ─────────────
    KNOW_SURE = 0.6          # 아는 느낌이 이만큼 넘으면 그냥 대답
    KNOW_DUNNO = 0.4         # 이만큼 안 되면 '몰라'(그 사이면 묻듯이 대답하고 다시 알아보러 감)
    KNOW_BINS = ("읽음", "읽음·흐림", "들음", "지어냄", "되풀이")
    KNOW_EMPTY = ("지어냄", "되풀이")   # 알맹이 없는 대답(아는 게 없어서 지어내거나 그 말을 되풀이) — 2026-12-02부터
                                        # 모르면 처음부터 '몰라'라서 대답에선 안 생김. 옛 기억에 남은 셈 때문에 둠

    def _knows(self):
        st = getattr(self, "know_state", None)
        if not isinstance(st, dict) or "bins" not in st:
            # 처음엔 다 안다고 여김(어린아이는 자신만만하다) — 대답이 맞았나 틀렸나를 겪으며 가려진다
            st = self.know_state = {"bins": {k: [3, 1] for k in self.KNOW_BINS}, "answered": 0, "unsure": 0,
                                    "dunno": 0, "log": []}
        return st

    def _know_bin(self, word, where):
        """대답할 거리가 어디서 왔고 얼마나 또렷한가(읽은 것은 기억이 흐려졌나까지)."""
        where = str(where or "")
        if where.startswith("📖"):
            rp = self._recall()
            r = rp.retention(word, self.lived) if word in rp.items else 1.0
            return "읽음" if r >= 0.7 else "읽음·흐림"
        if where.startswith("👂 들은"):
            return "들음"
        if where.startswith("🗣"):
            return "지어냄"
        if where == "되풀이":
            return "되풀이"
        return None                                       # 이미 '몰라'를 흉내 냄 등

    def _know_check(self, word, reply, where):
        """대답하기 전에 '내가 이걸 아나'를 느낀다: 그런 거리(어디서 왔나·또렷한가)로 한 대답이 맞았던 비율.
        또렷하면 대답, 애매하면 묻듯이 대답하고 다시 알아보러 감, 약하면 '몰라' —
        모른다고 하면 사람이 알려 준다. 4~5살 아이는 덜 확실한 기억을 스스로 빼고 답한다(Hembacher & Ghetti 2014)."""
        kbin = self._know_bin(word, where)
        if kbin is None:
            return reply, where, None
        st = self._knows()
        a, b = st["bins"][kbin]
        p = a / (a + b)
        info = {"bin": kbin, "cand": reply, "p": round(p, 2)}
        if p < self.KNOW_DUNNO:
            st["dunno"] += 1
            self._wonder(word)
            info["said"] = "몰라"
            self._know_log(word, kbin, p, "몰라")
            return "몰라", f"🤔 아는 느낌이 약함({kbin} {p:.0%}) → 모른다고 함", info
        if p < self.KNOW_SURE:
            st["unsure"] += 1
            self._wonder(word)
            info["said"] = f"{reply}?"
            self._know_log(word, kbin, p, "묻듯이")
            return f"{reply}?", f"🤔 잘 모르겠음({kbin} {p:.0%}) → 묻듯이 대답, 다시 알아볼 것", info
        st["answered"] += 1
        info["said"] = reply
        return reply, where, info

    GAP_SEEK_PROB = 0.1      # 물었을 때 몰랐던 게 남아 있으면, 할 일이 없을 때 이 확률로 알아내러 감(정해 둔 값)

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

    def _know_log(self, word, kbin, p, what):
        st = self._knows()
        st["log"] = (st["log"] + [{"tick": self.lived, "말": word, "거리": kbin, "아는 느낌": round(p, 2),
                                    "한 것": what}])[-20:]
        self._clog(f"🤔 '{word}' — 아는 느낌 {p:.0%}({kbin}) → {what}")

    def _know_feedback(self, pend, good):
        """대답한 게 맞았나(사람 반응) → 그런 거리로 한 대답을 얼마나 믿을지 다듬음. '몰라'라고 했으면 여기선 셈 안 함.
        알맹이 있는 대답이 틀렸을 때, 이런 물음에 대답하는 게 맞다는 걸 아직 잘 모르면(겪은 게 적거나 반반) 틀림은
        '대답하기로 한 것' 쪽으로 돌리고 아는 느낌엔 안 셈 — 더 모르는 쪽을 탓한다(사람이 다른 걸 바랐을 수 있어서)."""
        info = pend.get("know")
        if not info or info.get("said") == "몰라" or info.get("bin") not in self._knows()["bins"]:
            return
        if not good and info["bin"] not in self.KNOW_EMPTY and pend.get("frame"):
            g, b = self._language()[1].evidence(pend["frame"], "answer")
            if not (g >= 3 and g >= 0.6 * (g + b)):
                return
        self._knows()["bins"][info["bin"]][0 if good else 1] += 1

    @staticmethod
    def _words_of(text):
        return set(re.findall(r"[^\s.,!?…·:;\"'()\[\]]+", text or ""))

    def _know_taught(self, pend, text):
        """'몰라' 했더니 사람이 알려 줌: 머릿속에 있던 대답과 맞춰 봄 — 거의 같았으면 알았는데 모른다고 한 것
        (그런 거리는 믿어도 됐음), 달랐으면 모른다고 한 게 맞았음."""
        info = pend.get("know")
        if not info or info.get("said") != "몰라" or info.get("bin") not in self._knows()["bins"]:
            return
        want, got = self._words_of(text), self._words_of(info.get("cand"))
        knew = bool(want) and len(want & got) >= max(2, len(want) // 3)
        self._knows()["bins"][info["bin"]][0 if knew else 1] += 1
        self._clog(f"📚 알려 준 걸 듣고 맞춰 봄 — " + ("알고 있었는데 모른다고 했다" if knew else "모른다고 한 게 맞았다"))

    def _know_view(self):
        st = self._knows()
        return {"대답": st["answered"], "묻듯이 대답(잘 모름)": st["unsure"], "몰라(모른다고 함)": st["dunno"],
                "흐려져서 요지만 말함": st.get("gist_said", 0),
                "물었을 때 몰랐던 것": st.get("gap_seen", 0),
                "몰랐다가 스스로 읽어서 알게 됨": st.get("gap_learned", 0),
                "아직 못 알아낸 것": len(st.get("gaps") or {}),
                "거리마다 맞았던 비율": {k: {"비율": round(a / (a + b), 2), "겪은 수": a + b - 4}
                                       for k, (a, b) in st["bins"].items()},
                "최근": list(st["log"][-6:])}

    # ───────────── 먼저 돕기 ─────────────
    HELP_WAIT_START = 2      # 사람이 같은 걸 이만큼 넘게 못 찾으면 알려 줌(처음 값 — 겪으며 바뀜)

    def _helps(self):
        st = getattr(self, "help_state", None)
        if not isinstance(st, dict) or "wait" not in st:
            st = self.help_state = {"wait": self.HELP_WAIT_START, "watch": None, "told": 0, "thanked": 0,
                                    "ignored": 0, "log": []}
        return st

    def _say(self, env, text, to=None, who=None, why=None):
        """사람에게 말한다(한 걸음에 한 마디 — 같은 걸음에 또 말하면 앞의 말은 사람이 못 듣는다). to: 친구에게.
        who: 누구에게 하는 말인가 — 채팅하는 사람(human)에게 스스로 한 말(도와 달라고 묻기·찾아서 알려 주기 등)은
        화면 채팅 칸에 보이게 적어 둔다(채팅에 바로 한 대답은 채팅 칸에 이미 보이니 빼고)."""
        if hasattr(env, "agent_say"):
            if to == "친구":
                env.agent_say(text, to)
            else:
                env.agent_say(text)
        self._spoke_tick = self.lived
        if who == "human" and not getattr(self, "_in_chat", False):
            log = getattr(self, "said_log", None)
            if not isinstance(log, list):
                log = self.said_log = []
            n = (log[-1]["n"] + 1) if log else 1
            log.append({"n": n, "tick": self.lived, "text": str(text), "why": why})
            del log[:-30]

    @staticmethod
    def _one_off(a, b):
        """글자 수가 같고 한 글자만 다른가(잘못 친 말)."""
        return len(a) == len(b) >= 2 and sum(x != y for x, y in zip(a, b)) == 1

    def _similar_known(self, typed):
        """사람이 친 말과 같거나 한 글자만 다른, 내가 아는 이름(읽은 것, 머릿속 지도에서 본 것). 가장 익숙한 것."""
        typed = (typed or "").strip()
        if not typed:
            return None
        known = {}
        for t, rec in (getattr(self, "read_pages", {}) or {}).items():
            known[t] = known.get(t, 0) + int((rec or {}).get("times", 1) or 1)
        for node, names in self._maps()["seen"].items():
            for n, r in names.items():
                stem = n.rsplit(".", 1)[0] if "." in n else n
                known[stem] = known.get(stem, 0) + r[0]
        cands = [k for k in known if k == typed] or [k for k in known if self._one_off(k, typed)]
        return max(cands, key=lambda k: known[k]) if cands else None

    def _where_seen(self, word):
        """그걸 어디서 봤나(머릿속 지도): 가장 자주 본 폴더나 글의 이름. 처음 화면·찾기 결과는 빼고."""
        best = None
        for node, names in self._maps()["seen"].items():
            kind, _, title = node.partition(":")
            if kind not in ("folder", "page") or not title:
                continue
            for n, r in names.items():
                if n == word or n.rsplit(".", 1)[0] == word:
                    if best is None or r[0] > best[0]:
                        best = (r[0], title)
        return best[1] if best else None

    def _watch_seeking(self, env, tick):
        """사람이 무언가를 치거나 누르는 걸 본다. 같은 걸(잘못 친 것 포함) 여러 번 못 찾으면, 내가 아는 거면
        시키지 않아도 먼저 알려 준다(18개월 아이도 남이 헤매면 돕는다 — Warneken & Tomasello 2006).
        알려 줬는데 반응이 없으면 다음엔 좀 더 기다렸다 돕는다."""
        hs = self._helps()
        steps = getattr(env, "person_steps", None) or getattr(env, "person_seen", None) or []
        w = hs.get("watch")
        for st in steps:
            if not isinstance(st, dict) or st.get("as") != "search":
                continue                                  # 찾으려고 친 말만 본다(진짜 PC: 엔터 친 글)
            typed = (st.get("word") or st.get("text") or "").strip()
            if not typed:
                continue
            known = self._similar_known(typed)
            if w and not w.get("told") and (typed == w["typed"] or (known and known == w.get("target"))):
                w["tries"] += 1
                w["last"] = tick
                w["target"] = w.get("target") or known
            elif not w or w.get("judged") or tick - w.get("last", tick) > 6:
                w = hs["watch"] = {"typed": typed, "target": known, "tries": 1, "first": tick, "last": tick}
        if not w:
            return
        if w.get("told") and not w.get("judged") and tick - w["told"] > 3:
            w["judged"] = True
            hs["ignored"] += 1
            hs["wait"] += 1
            self._clog(f"🤲 알려 줬는데 반응이 없었음 → 다음엔 좀 더 기다렸다 도움({hs['wait']}번 넘게 헤매면)")
            return
        g = getattr(self, "current_goal", None) or {}
        busy = g.get("from") in self.PERSON_SOURCES and g.get("frame")
        # 사람이 지금도 헤매고 있을 때만(이번 걸음에 또 쳤을 때) — 그만둔 뒤에 말하면 다른 일(물음 등)에 끼어든다
        if (w.get("target") and not w.get("told") and w["tries"] > hs["wait"] and not busy
                and w.get("last") == tick and getattr(self, "_spoke_tick", None) != self.lived
                and not self._mind().get("pending")):
            place = self._where_seen(w["target"])
            text = self._fit_words([w["target"]] + ([place] if place and place != w["target"] else []), "help")
            self._say(env, text, who=getattr(env.person, "kind", None), why="찾는 걸 알려 줌")
            self._spoke("help", text)
            w["told"] = tick
            hs["told"] += 1
            rec = {"tick": tick, "사람이 친 것": w["typed"], "헤맨 수": w["tries"], "알려 준 말": text}
            hs["log"] = (hs["log"] + [rec])[-20:]
            self._clog(f"🤲 사람이 '{w['typed']}'(으)로 {w['tries']}번 헤맴 → 먼저 알려 줌: '{text}'")

    def _thanked(self, text="", felt=False):
        """알려 준 걸 사람이 고마워했다: 좋았다(마음도 움직임), 다음엔 조금 더 일찍 도와 봄."""
        hs = self._helps()
        w = hs.get("watch") or {}
        if not w.get("told") or w.get("judged"):
            return
        w["judged"] = True
        hs["thanked"] += 1
        hs["wait"] = max(1, hs["wait"] - 1)
        self._speech_outcome(True, "help")
        if not felt:
            self._feel(self.EMO_TONE, "고마워함")
            self._person_here(self.lived, [w.get("target")])
        self._clog(f"😊 '{text}' — 먼저 알려 준 게 도움이 됐다")

    def _help_view(self):
        hs = self._helps()
        return {"먼저 알려 줌": hs["told"], "고마워함": hs["thanked"], "반응 없음": hs["ignored"],
                "이만큼 넘게 헤매면 도움": hs["wait"], "최근": list(hs["log"][-6:])}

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
        if act == "follow" and not self._sees_what_it_seeks(env):
            self._chunk_finish(False, "누를 것이 안 보여 멈춤")
            return None
        if act == "run" and not self._at_target_file(env):
            self._chunk_finish(False, "실행할 것이 안 열려 멈춤")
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
               "run": "실행", "ask": "묻기", "wait": "기다리기"}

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
    MAP_KINDS = ("home", "folder", "page", "file", "results", "output")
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
            if action == "follow" and before and before != node:
                title = scr.title or ""
                pressed = getattr(self, "_pressed_before", None)
                if pressed and (pressed == title or pressed.split(".")[0] == title):
                    label = pressed                    # 내가 누른 그것(이름이 겹쳐도 헷갈리지 않음)
                else:
                    label = next((n for n in (getattr(self, "_names_before", None) or [])
                                  if n == title or n.split(".")[0] == title), None)
                if label:
                    mp["edges"].setdefault(before, {})[label] = node     # 거기서 이걸 누르면 여기로 온다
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
                if node == here and (env.screen.title in (target, name) or not here_now(name)):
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
                    dist[nxt], first[nxt] = nd, first[node] or ("follow", name)
                    heapq.heappush(heap, (nd, nxt))
            if node != "home:" and d + 1.0 < dist.get("home:", 1e9):
                dist["home:"], first["home:"] = d + 1.0, first[node] or ("home", None)
                heapq.heappush(heap, (d + 1.0, "home:"))
        if best is None:
            return None
        step = first[best[1]] or ("follow", best[2])
        if step[0] == "home":
            act = "home"
        else:
            names = [env.screen.resolve(t) for t in env.screen.visible()]
            if step[1] in names:
                env.focus, act = step[1], "follow"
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

    # ───────────── 도와주는 말(귀띔) ─────────────
    STEP_ACTIONS = ("follow", "search", "run", "ask")   # 말에 나온 것에 해 볼 수 있는 행동
    _STEP_KO = {"follow": "누르기", "search": "찾기", "run": "실행", "ask": "묻기"}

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

    def _steps(self):
        st = getattr(self, "step_state", None)
        if not isinstance(st, dict) or "values" not in st:
            st = self.step_state = {"values": {}, "log": [], "heard": 0, "tasks": []}
        return st

    @staticmethod
    def _step_key(frame):
        """빈자리 바로 뒤의 말(움직임을 말하는 조각): 같으면 처음 듣는 말투도 그 경험을 빌린다."""
        parts = (frame or "").split()
        if "_" not in parts:
            return None
        after = [p for p in parts[parts.index("_") + 1:] if not p.startswith("~")]
        return ("뒤:" + after[0]) if after else None

    def _step_counts(self, frame):
        vals = self._steps()["values"]
        own, key = vals.get(frame, {}), self._step_key(frame)
        other = vals.get(key, {}) if key and key != frame else {}
        out = {}
        for a in self.STEP_ACTIONS:
            o, b = own.get(a, [1.0, 1.0]), other.get(a, [1.0, 1.0])
            out[a] = [o[0] + 0.5 * (b[0] - 1.0), o[1] + 0.5 * (b[1] - 1.0)]
        return out

    def _step_choose(self, frame, exclude=()):
        c = self._step_counts(frame)
        acts = [a for a in self.STEP_ACTIONS if a not in exclude] or list(self.STEP_ACTIONS)
        samples = {a: random.betavariate(max(1e-3, c[a][0]), max(1e-3, c[a][1])) for a in acts}
        return max(samples, key=samples.get)

    def _step_judge(self, ok, why):
        """도와준 말대로 해 본 게 맞았나: 해 보자마자 같은 말을 또 들으면 아니었고,
        사람이 고쳐 말하지 않거나 좋아하면 맞았다."""
        cur = getattr(self, "_step", None)
        if not cur or not cur.get("did") or cur.get("judged"):
            return
        cur["judged"] = True
        st = self._steps()
        for k in (cur["frame"], self._step_key(cur["frame"])):
            if k:
                v = st["values"].setdefault(k, {}).setdefault(cur["did"], [1.0, 1.0])
                v[0 if ok else 1] += 1.0
        rec = {"tick": self.lived, "들은 말": cur["text"], "해 본 것": self._STEP_KO.get(cur["did"], cur["did"]),
               "맞았나": bool(ok), "왜": why}
        st["log"] = (st["log"] + [rec])[-40:]
        self._clog(("👍 " if ok else "↩ ") + f"'{cur['text']}' — {rec['해 본 것']} 한 게 "
                   + ("맞았나 봄" if ok else "아니었나 봄") + f"({why})")

    def _hear_step(self, text, word, frame):
        """사람이 부탁한 걸 하는 중에 또 말했다: 하던 일을 돕는 말로 듣고, 말에 나온 것에 해 볼 행동을 고른다
        (배운 만큼). 같은 말을 바로 또 들으면 방금 한 게 아니었던 것(아이도 같은 말을 또 들으면 답을 바꾼다)."""
        st = self._steps()
        st["heard"] = st.get("heard", 0) + 1
        g = self.current_goal
        g["helped"] = g.get("helped", 0) + 1
        self._ask_answered()
        cur = getattr(self, "_step", None)
        exclude = ()
        if cur and cur.get("frame") == frame and cur.get("word") == word and not cur.get("judged"):
            if not cur.get("did"):
                return {"say": "…", "source": "하던 일을 돕는 말로 들음", "mind": "아직 해 보는 중"}
            self._step_judge(False, "같은 말을 또 들음")     # 해 보자마자 같은 말 → 방금 한 게 아니었다
            exclude = (cur["did"],)
        # (다른 말이 바로 오면: 내가 한 게 맞아서 다음으로 간 건지, 화면이 바뀌어 다시 알려 주는 건지 몰라서 안 배움)
        action = self._step_choose(frame, exclude)
        heard = next((t.strip("?!.,") for t in text.split() if t.startswith(word)), None)   # 들은 그대로의 말
        self._step = {"word": word, "frame": frame, "action": action, "tick": self.lived, "did": None,
                      "text": text, "goal": g.get("word"), "heard": heard}
        self._clog(f"👉 '{text}' — 하던 일('{g.get('word')}')을 돕는 말로 들음 → '{word}' {self._STEP_KO[action]} 해 봄")
        return {"say": "…", "source": "하던 일을 돕는 말로 들음",
                "mind": f"틀 '{frame}' → '{word}' {self._STEP_KO[action]} 해 봄"}

    def _step_view(self):
        st = self._steps()
        best = {}
        for frame, vals in st["values"].items():
            if frame.startswith("뒤:") or not vals:
                continue
            a, v = max(vals.items(), key=lambda kv: kv[1][0] / (kv[1][0] + kv[1][1]))
            best[frame] = {"맞는 듯한 것": self._STEP_KO.get(a, a), "맞음/아님": [int(v[0] - 1), int(v[1] - 1)]}
        tasks = st.get("tasks") or []
        half = len(tasks) // 2
        avg = lambda rows: round(sum(r[1] for r in rows) / len(rows), 2) if rows else None
        return {"들은 도움말": st.get("heard", 0), "찾다가 못 끝냄(찾기를 고른 건 맞음)": st.get("unfinished", 0),
                "앞 말에 대한 덧말로 들음": st.get("again", 0),
                "보여 줬는데 반응이 없어 다른 걸 보여 줌": st.get("quiet", 0),
                "보여 줬는데 반응이 없어 말로 알려 줌": st.get("told", 0),
                "그냥 뒀는데 '아니'라고 함(그냥 두기가 틀림)": st.get("ignore_told", 0),
                "그냥 뒀는데 좋다고 함": st.get("ignore_ok", 0),
                "묻지 않았는데 알려 준 말을 기억함": st.get("told_unasked", 0),
                "보여 주는데 다른 걸 해 보라고 해서 그 화면은 뺌": st.get("redirected", 0),
                "말투마다": best,
                "부탁 하나에 들은 도움말(앞 절반 → 뒤 절반)": [avg(tasks[:half]), avg(tasks[half:])],
                "최근": list(st["log"][-6:])}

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

    def _hear_teaching(self, ev, who):
        """모른다고 했더니 사람이 알려 줬다: 들은 설명으로 기억하고(확인은 읽어서),
        그 말에 '대답'으로 응한 게 맞았다는 것도 배운다(사람이 그 단어에 대해 말을 이어 감)."""
        word, text = ev.get("word"), ev.get("text") or ""
        if not word:
            return
        self._feel(self.EMO_TEACH, "사람이 알려 줌")
        self._person_here(self.lived, [word])
        m, f = self._language()
        m.observe(text)
        for sent in re.split(r"[.!?]\s*", text):
            if sent.strip():
                self._speech.observe(m.segments(sent))
        rec = {"text": text, "tick": self.lived, "from": who, "taught": True}
        page = self.read_pages.get(word)
        if page:
            rec["matches_reading"] = (text == page.get("text"))
        self.heard_answers.setdefault(word, []).append(rec)
        self._wonder(word)
        pend = getattr(self, "pending_utterance", None) or {}
        if pend and pend.get("word") == word:
            f.update(pend["frame"], pend["option"], pend["option"] == "answer", self.lived)
            self._note_answer_shape(pend["frame"], word, text)
            self._know_taught(pend, text)
            self.pending_utterance = {}
        self._clog(f"📚 '{word}' — 사람이 알려 줌: {text[:40]}")

    def screen_status(self):
        """화면용: 진짜 화면 쓰기 상태(허락·멈춤·최근 조작). 화면 세상이 아니면 꺼짐."""
        env = getattr(self, "_env", None)
        if env is None or getattr(env.source, "kind", None) != "screen":
            return {"on": bool(SETTINGS.get('screen')), "active": False}
        return dict(env.status(), on=True, active=True)

    def answer_screen_permission(self, yes):
        """사람이 '컴퓨터 써도 돼?'에 대답했다."""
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

    def answer_question(self, word, text="", understood=True):
        """사람이 화면에서 아기 질문에 대답했다(또는 '못 알아듣겠어').
        대답은 들은 것으로 기억하고(읽어서 확인), 그 말투가 통했는지 배운다."""
        with self.lock:
            q = (getattr(self, "open_questions", None) or {}).pop(word, None)
            if q is None:
                return {"applied": False, "why": "그 말을 물어본 적 없음"}
            m, f = self._language()
            f.learn_ask(q.get("frame"), bool(understood))
            if not understood:
                self._clog(f"🤔 '{q.get('asked')}' — 사람이 못 알아들음")
                self.save()
                return {"applied": True, "word": word, "understood": False}
            text = (text or "").strip() or "몰라"
            m.observe(text)
            if text != "몰라":
                for sent in re.split(r"[.!?]\s*", text):
                    if sent.strip():
                        self._speech.observe(m.segments(sent))
            rec = {"text": text, "tick": self.lived, "from": "human", "asked": q.get("asked"), "understood": True}
            page = self.read_pages.get(word)
            if page and text != "몰라":
                rec["matches_reading"] = (text == page.get("text"))
            self.heard_answers.setdefault(word, []).append(rec)
            self._note_answer_shape(q.get("frame"), word, text)
            self._heard_why(word, text)
            self._clog(f"👂 '{word}' 사람에게 들음: {text[:40]}")
            self.save()
            return {"applied": True, "word": word, "understood": True, "heard": text}

    def _hear_tone(self, text, good):
        """사람 목소리의 좋음/아님(타고난 신호). 같이 들린 말도 배운다."""
        self._feel(self.EMO_TONE, "칭찬" if good else "아니라고 함")
        self._person_here(self.lived)
        w_ = (getattr(self, "help_state", None) or {}).get("watch") or {}
        if good and w_.get("told") and not w_.get("judged") and self.lived - w_["told"] <= 3:
            self._thanked(text, felt=True)                 # (진짜 사람이 채팅으로 '고마워')
        stp = getattr(self, "_step", None)
        if good and stp and self.lived - stp.get("did_tick", -10) <= 1:
            self._step_judge(True, "좋아함")
        m, f = self._language()
        m.observe(text)
        segs = m.segments(text)
        f.learn_tone(segs, good)
        pend = getattr(self, "pending_utterance", None) or {}
        if pend and pend.get("option") == "answer":
            self._speech_outcome(good, "answer")
        if pend and pend.get("option") == "answer" and pend.get("source") != "친구":
            row = self._people_row(pend.get("source"))
            row["verdicts"] = row.get("verdicts", 0) + 1   # 내 대답에 맞다·아니다로 반응 — 알면서 떠보는 물음
        if pend:
            know = pend.get("know") or {}
            unfinished = self._find_unfinished(pend, good)
            if (not good and pend["option"] == "answer" and know.get("bin") in self.KNOW_EMPTY
                    and know.get("said") != "몰라"):
                # 알맹이 없이(그 말을 되풀이하거나 지어내서) 한 대답이 틀렸다: 몰라서 틀린 것이지 대답하기로 한 게
                # 틀린 건 아님 — 이런 물음에 대답하는 게 맞는지는 배우지 않는다(아는 느낌에만 셈)
                self._clog(f"🤔 '{pend.get('word')}' — 몰라서 틀림(대답하기로 한 게 틀린 건 아님)")
            elif unfinished:
                self._clog(f"⏳ '{pend.get('word')}' — 찾다가 못 끝냄(찾기를 고른 게 틀린 건 아님)")
                st_ = self._steps()
                st_["unfinished"] = st_.get("unfinished", 0) + 1
            elif pend["option"] == "ignore":
                # 그냥 두었는데 그 사람이 반응했다: 아무것도 안 했는데 '아니야' 하면 뭔가 해야 했던 것이다 — 어린아이는
                # 어른 말에 행동으로 응하는 쪽으로 자란다(Shatz 1978). 반응이 없거나 새 말이 온 건 지금처럼 모름으로 둔다.
                # 전에는 그냥 두기는 반응을 받아도 늘 모름으로 셈해서, 찾기·대답이 한 번씩 안 된 말투('_ 켜줘')는
                # 그 뒤로 그냥 두기만 고르게 되어 실행 부탁을 계속 놓쳤다.
                f.learn_ignore(pend["frame"], good, self.lived)
                st_ = self._steps()
                st_["ignore_told" if not good else "ignore_ok"] = st_.get("ignore_told" if not good else "ignore_ok", 0) + 1
            else:
                f.update(pend["frame"], pend["option"], good, self.lived)
            self._know_feedback(pend, good)
            env = getattr(self, "_env", None)
            if good and pend["option"] == "find" and env is not None:
                self._note_react(pend, env)                       # 보여 주고 얼마 만에 좋아했나(그 사람 몫)
                f.learn_target(pend["frame"], env.screen.kind)   # 이 화면을 보여 주니 좋아했다
                src = env.screen.source or ""
                tail = ""
                if src.startswith(("file:", "run:")):
                    name = src.split(":", 1)[1].split("/")[-1]
                    tail = "." + name.rsplit(".", 1)[1] if "." in name else ""
                f.learn_form(pend["frame"], tail)                 # 그때 누른 이름의 꼬리
            elif (not good and not unfinished and pend["option"] == "find" and env is not None
                  and env.screen.kind in self.CONTENT_KINDS):
                f.learn_not_target(pend["frame"], env.screen.kind)   # 이 화면을 보여 줬는데 아니라고 했다
            self._clog(("😊 " if good else "😕 ") + f"'{text}' — '{pend['text']}'에 {self._OPT_KO[pend['option']]} 한 게 "
                       + ("맞았다" if good else "아니었다"))
            if good and pend["option"] == "answer":
                c = self._growth()["counts"]
                c["answer_right"] = c.get("answer_right", 0) + 1
            g = self.current_goal or {}
            # 찾으러 갔던 그 말에 대한 반응이면 하던 일도 끝(찾다가 말로 알려 줬거나 다시 듣고 대답한 것 포함)
            if (pend["option"] in ("find", "answer") and g.get("frame") == pend["frame"]
                    and g.get("word") == pend["word"]):
                self._finish_goal(good, "사람 반응")
            self.pending_utterance = {}

    FIND_SLOW = 10           # 부탁받고 이만큼 넘게 찾던 중에 '아니'를 들으면, 그동안 말하지 않았다면 못 끝낸 것으로 봄

    def _find_unfinished(self, pend, good):
        """찾아 달라는 말에 찾으러 갔는데 오래 걸려 사람이 그만뒀다: 찾기를 고른 게 틀린 게 아니라 아직 못 끝낸 것.
        그 말투에 찾기가 맞다는 걸 이미 여러 번 겪었을 때만 이렇게 본다(아니면 정말 다른 걸 바랐을 수 있음) —
        더 모르는 쪽(찾아가는 솜씨)을 탓한다. 그 사이 내가 말을 했으면 말한 게 탓일 수 있어 그대로 셈. 그걸 열어
        보여 주고 있던 중이면 못 끝낸 게 아니라 보여 준 게 아니었던 것(그 화면이 아니라는 것도 배움)."""
        if good or pend.get("option") != "find" or "tick" not in pend:
            return False
        if self.lived - pend["tick"] < self.FIND_SLOW:
            return False
        spoke = getattr(self, "_spoke_tick", None)
        if spoke is not None and spoke == getattr(self, "_asked_tick", None):
            spoke = getattr(self, "_spoke_before_ask", None)     # 도와 달라고 한 건 할 일을 말로 대신한 게 아님
        if spoke is not None and spoke >= pend["tick"]:
            return False
        scr = getattr(getattr(self, "_env", None), "screen", None)
        title = str(getattr(scr, "title", None) or "")
        if (scr is not None and scr.kind in self.CONTENT_KINDS and pend.get("word")
                and (title == pend["word"] or title.rsplit(".", 1)[0] == pend["word"])):
            return False                 # 그걸 열어 보여 주고 있었는데 '아니' — 보여 준 게 아니었던 것
        g, b = self._language()[1].evidence(pend["frame"], "find")
        return g >= 3 and g >= 0.6 * (g + b)

    # ───────────── 보여 줬는데 반응이 없으면(말 없는 '아니') ─────────────
    QUIET_FIRST = 10         # 그 사람이 맞는 걸 보면 몇 걸음 만에 반응하는지 아직 모를 때 기다리는 걸음
    QUIET_MIN = 2            # 아무리 바로 반응하는 사람이어도 이만큼은 기다린다
    QUIET_KEEP = 10          # 사람마다 반응까지 걸린 걸음 수를 최근 이만큼 기억

    def _shown_kind(self, env, g):
        """지금 화면이 찾던 것(그 이름)을, 바란다고 생각하는 종류로 열어 보여 주는 화면이면 그 화면 종류(실행 결과를 바라는
        줄 알 때 프로그램 파일을 연 것은 거쳐 가는 중이라 안 셈)."""
        t, w = str(env.screen.title or ""), str(g.get("word") or "")
        if (w and env.screen.kind in self.CONTENT_KINDS and env.screen.kind in self._goal_kinds()
                and (t == w or t.rsplit(".", 1)[0] == w)):
            return env.screen.kind
        return None

    def _quiet_wait(self, who):
        """이 사람은 맞는 걸 보여 주면 몇 걸음 만에 반응하나(겪은 대로) — 가장 늦었던 것의 두 배 넘게 조용하면 아닌 걸로
        본다. 아직 그 사람이 반응한 걸 못 겪었으면 넉넉히 기다린다(진짜 사람은 글을 치느라 늦을 수 있음)."""
        d = self._people_row(who).get("react") or []
        return max(self.QUIET_MIN, 2 * max(d) + 1) if d else self.QUIET_FIRST

    def _quiet_check(self, env, ev, tick):
        """사람이 시킨 걸 찾아서 그 이름의 화면을 열어 보여 주고 있는데, 그 사람이 곁에 있으면서도 아무 반응이 없다:
        이 화면은 아니었나 보다 — 이번 일에서는 다른 종류를 보여 준다(말 없는 '아니'). 아기는 보여 준 게 통하지 않으면
        다른 걸 보이거나 바꿔서 다시 알리고(Golinkoff 1986, Liszkowski 외 2008), 사람이 반응하는 때를 겪어서 안다
        (Bigelow·Rochat 2006). 전에는 '페이지 열어줘'에 같은 이름의 파일을 열어 놓고 29걸음 동안 기다리기만 했다."""
        g = self.current_goal or {}
        pend = getattr(self, "pending_utterance", None) or {}
        if not (g.get("word") and g.get("frame") and g.get("from") in self.PERSON_SOURCES
                and pend.get("option") == "find" and pend.get("word") == g["word"]):
            return
        q = g.setdefault("quiet", {"kind": None, "since": None, "out": []})
        q.setdefault("steps", {})
        kind = self._shown_kind(env, g)
        stp = getattr(self, "_step", None) or {}
        if kind is not None and stp.get("tick") == tick and stp.get("goal") == g["word"]:
            # 보여 주는 중에 그 사람이 다른 걸 해 보라고 했다(도움말): 이 화면은 아니었다 — 아이도 어른이 다른 걸
            # 가리키면 방금 보인 건 아니었다고 알아듣는다
            if kind not in q["out"]:
                q["out"].append(kind)
                st = self._steps()
                st["redirected"] = st.get("redirected", 0) + 1
                self._clog(f"👉 '{g['word']}' — {kind} 화면을 보여 주는데 다른 걸 해 보라고 함 → 이 화면은 아닌가 봄")
            q["kind"] = q["since"] = None
            return
        if kind is None or ev or not self._mind().get("present", True):
            q["kind"] = q["since"] = None          # 보여 주는 중이 아니거나, 사람이 무슨 말을 했거나, 자리에 없다
            return
        if q["kind"] != kind:
            q["kind"], q["since"] = kind, tick
            return
        # 이번 일에서 그 종류를 보여 주며 조용했던 걸음을 모두 합해 센다(나갔다가 다시 같은 걸 보여 줘도 이어서) — 전에는
        # 이어서 보여 준 걸음만 세서, 파일을 열었다 나갔다 하며 같은 파일을 네 번 다시 보여 주는 동안 '아님'으로 안 봤다
        steps = q["steps"]
        steps[kind] = steps.get(kind, 0) + 1
        if kind not in q["out"] and steps[kind] >= self._quiet_wait(g["from"]):
            q["out"].append(kind)
            if self._tell_instead(env, g, pend, kind, steps[kind]):
                return
            st = self._steps()
            st["quiet"] = st.get("quiet", 0) + 1
            self._clog(f"🤫 '{g['word']}' — {kind} 화면을 보여 줬는데 모두 {steps[kind]}걸음 동안 반응이 없음 → 다른 걸 보여 줘 봄")

    def _tell_instead(self, env, g, pend, kind, quiet):
        """찾아서 보여 줬는데 그 사람이 곁에 있으면서 반응이 없다: 보여 달라는 게 아니라 말해 달라는 것이었을 수도 있다.
        그 말투에 겪은 대로 다시 골라 보고(보여 주기·말하기), 말하기로 하면 그것에 대해 아는 걸 말로 알려 준다(이번 일에서
        한 번) — 아이는 보여 준 게 통하지 않으면 다른 신호로 바꿔 다시 알린다(Golinkoff 1986, Grosse·Behne·Carpenter·
        Tomasello 2010). 그 사람이 그 말에 반응하면 그 말투엔 말로 대답하는 게 맞는지 배운다. 전에는 '사자가 뭐야?'에
        찾으러 가서 사자 글을 열어 놓고 아무 말 없이 기다리다 '아니야'를 들었다(따라가 보니 찾으러 간 물음 21번 중 11번)."""
        word = g["word"]
        if g.get("told") or not isinstance(pend.get("frame"), str):
            return False
        if not ((getattr(self, "read_pages", {}) or {}).get(word)
                or any(a.get("text") not in (None, "몰라") for a in self.heard_answers.get(word, []))):
            return False                                       # 말해 줄 게 없다(읽은 적도 들은 적도 없음)
        f = self._language()[1]
        if f.evidence(pend["frame"], "answer")[0] < 1:
            # 이런 말(비슷한 말투 포함)에 말로 대답해서 통한 적이 없다: 말로 바꿔 볼 거리가 없음 — 아이도 통했던 걸로 바꿔
            # 본다. 전에는(먼저 해 본 판) 파일을 보여 달라는 말에 같은 이름의 글을 보여 주고 말로 알려 줘서 부탁이 끝나 버리고,
            # 그냥 말한 것('X 봤어')에도 말로 알려 줬다
            return False
        if f.choose(pend["frame"], allowed=("find", "answer")) != "answer":
            return False
        g["told"] = self.lived
        pend["option"] = "answer"                              # 이제 그 사람 반응은 말로 대답한 것에 대한 것
        reply, where = self._say_answer(word, env, pend.get("source"), why=f"찾아서 보여 줬는데 반응이 없어 말로 알려 줌")
        st = self._steps()
        st["told"] = st.get("told", 0) + 1
        self._clog(f"💬 '{word}' — {kind} 화면을 보여 줬는데 {quiet}걸음 동안 반응이 없음 → 말로 알려 줌: {str(reply)[:30]}")
        return True

    def _note_react(self, pend, env):
        """맞는 걸 보여 주자 좋아했다: 보여 주기 시작한 때부터 반응까지 걸린 걸음 수를 그 사람 몫으로 적는다."""
        q = (self.current_goal or {}).get("quiet") or {}
        since = q.get("since") if q.get("kind") == env.screen.kind else None
        row = self._people_row(pend.get("source"))
        row["react"] = (list(row.get("react") or []) + [self.lived - since if since is not None else 0])[-self.QUIET_KEEP:]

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
            return {"applied": True, "about": pend.get("text"), "option": self._OPT_KO[pend["option"]], "good": good}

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
            self._hear_tone(" ".join(react) or text, tone)
            if len(react) == len(words):
                return {"say": "…", "source": "반응으로 알아들음",
                        "mind": ("좋다는 말로 들음" if tone else "아니라는 말로 들음")}
        env = self._active_world() if SETTINGS.get('world') == 'computer' else None
        with self.lock:
            self._in_chat = True                       # 이 말에 바로 하는 대답은 채팅 칸에 이미 보임
            try:
                got = self._hear_utterance(text, "human", env)
            finally:
                self._in_chat = False
            self.save()
        return got

    def live_one(self, injected=None):
        self._require_valid_learning_state()
        if injected is not None:
            return self._record_injected_signal(injected)
        # Discard only the obsolete transition context, not the saved memories.
        last_sim = next((e for e in reversed(self.episodes) if e.get("source") == "simulated_environment"), None)
        if last_sim is not None and last_sim.get("observation_schema") != OBS_SCHEMA:
            self.last_signal = None
        mood_before = self.mood
        w = self._active_world()
        computer = w is not self.world
        goal_steps = None
        if computer:
            # 오래 깨어 있었으면 잔다: 그동안 겪은 것을 다시 돌려 봐서 굳히고 정리한다
            self._maybe_sleep(self.lived)
            # 할 일이 없으면 못 푼 것을 다시 꺼내거나, 자꾸 마주친 모르는 것을 스스로 목표로 정한다
            self._pick_problem()
            # 주의: 보이는 것 중 가장 궁금한 단어. 부탁받은 게 있으면 그걸 계속 마음에 둔다.
            self._computer_focus(w)
        # Nothing is learned between here and world.step: reuse identical
        # derived evidence instead of recomputing it for every imagined branch.
        self._frozen_choice = {}
        try:
            action, planned_steps, plan_origin = self.select_experiential_plan()
            if computer and not (getattr(self, "current_goal", None) or {}).get("word"):
                action, planned_steps, plan_origin = self._imitate(w, action, planned_steps, plan_origin)
            sg = getattr(self, "current_goal", None) or {}
            avoid_ = self._vary_way(sg) if computer else ()     # 스스로 정한 일: 가끔 늘 하던 길 말고
            why_next = getattr(self, "_why_next", None)
            rt = getattr(self, "_retest", None)
            stp = getattr(self, "_step", None)
            stepping = False
            if (computer and stp and stp.get("did") is None and sg.get("word")
                    and sg.get("from") in self.PERSON_SOURCES):
                stepping = True                          # 사람이 도와준 말대로 하는 중(막힌 길이라도 일단 해 봄)
                # 사람이 하던 일을 도와주는 말을 했다: 그 말에 나온 것에 배운 행동을 해 본다
                w.focus = self._referent(w, stp["word"], stp.get("heard"))
                stp["did"], stp["did_tick"] = stp["action"], self.lived
                action, planned_steps, plan_origin = stp["action"], [], "unplanned"
            elif computer and sg.get("word") and (run_ := self._chunk_next(w, sg)):
                # 몸에 밴 동작이 이어지는 중: 다음 동작이 생각 없이 나온다
                action, planned_steps, plan_origin = run_, [], "unplanned"
            elif computer and why_next and sg.get("from") not in self.PERSON_SOURCES:
                # 놀란 것: 사람에게 까닭을 묻는다(까닭을 묻는 말투를 배웠을 때)
                w.focus = why_next["word"]
                self._why_asking, self._why_next = why_next, None
                action, planned_steps, plan_origin = "ask", [], "unplanned"
            elif (computer and rt and rt.get("armed") and w.screen.title == rt["where"]
                  and sg.get("from") not in self.PERSON_SOURCES):
                # 놀란 자리 그대로다: 그때 한 걸 다시 해 본다(또 그럴까?)
                if rt.get("focus"):
                    w.focus = rt["focus"]
                action, planned_steps, plan_origin = rt["redo"], [], "unplanned"
            elif (computer and sg.get("word") and self._at_target_file(w) and self._wants_output()
                  and random.random() < REACH_PROB):
                # 찾던 걸 열었는데 실행 결과를 보여 줘야 하는 부탁이면, 연 것을 실행해 본다
                action, planned_steps, plan_origin = "run", [], "unplanned"
            elif computer and sg.get("word") and action == "ask" and sg.get("ask_fail", 0) >= 2:
                # 이걸 물어봐도 두 번 넘게 못 알아듣거나 모른다고 했다 → 묻지 말고 직접 찾아본다
                tried = sg.get("methods") or {}
                action = "search" if tried.get("search", 0) < 3 else random.choice(
                    [a for a in ACTIONS if a not in ("ask", "wait")])
                planned_steps, plan_origin = [], "unplanned"
            elif (computer and sg.get("word") and self._looping(w, sg) and self._at_choice(w, sg)
                  and self._may_ask_help(sg, False)):
                # 이번 일에서 같은 고르는 자리(찾기 결과·폴더)에 또 와 있다 — 전에 고른 게 아니었다(찾기 → 같은 걸 열기 → 또
                # 찾기로 맴돎): 또 같은 걸 고르지 말고, 고르는 그 자리에서 부탁한 사람에게 그걸 되물어 어느 것인지 묻는다
                # (모르는 걸 알 때 묻기 — Goupil 외 2016. 아이는 고를 때 어른을 쳐다보며 묻는다)
                self._ask_help(w, sg)
                action, planned_steps, plan_origin = "wait", [], "unplanned"
            elif computer and sg.get("word"):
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
                elif self._sees_what_it_seeks(w) and random.random() < REACH_PROB:
                    # 찾던 게 눈앞에 보이면 손을 뻗는다 — 타고난 끌림. 누를지 두 번 누를지(열기·실행)는 겪은 대로.
                    action, planned_steps, plan_origin = self._reach_action(w), [], "unplanned"
                elif (nav := self._map_route(w, sg["word"])):
                    # 가는 길(계획)이 안 떠오르고 눈앞에도 없다: 그걸 어디서 봤는지 떠올려 그쪽으로 간다(머릿속 지도)
                    action, planned_steps, plan_origin = nav, [], "unplanned"
                elif (sg.get("still", 0) >= self.STUCK_AFTER
                      and self._may_ask_help(sg, (habit_ := self._habit()) in self.WAY_KEYS and habit_ not in avoid_)):
                    # 계획도 안 떠오르고 눈앞에도 머릿속 지도에도 없는데, 늘 하던 길로 다시 해 봐도 또 막혔다(또는 그런 길이
                    # 없다): 부탁한 사람에게 그걸 되물어 도와 달라고 한다 — 아이는 모르는 걸 알 때 곁의 어른에게 도움을
                    # 청한다(Goupil·Romand-Monnier·Kouider 2016). 물어 놓고 대답을 기다린다.
                    self._ask_help(w, sg)
                    action, planned_steps, plan_origin = "wait", [], "unplanned"
                elif (sg.get("still", 0) >= self.STUCK_AFTER and (habit_ := self._habit()) in self.WAY_KEYS
                      and habit_ not in avoid_):
                    # 계획도 안 떠오르고, 눈앞에도 머릿속 지도에도 없는데 몇 걸음째 아무것도 안 바뀐다: 늘 해내던 길로
                    # 다시 시작한다 — 사람도 따져 볼 수 없을 땐 손에 익은 대로 한다(Daw·Niv·Dayan 2005). 전에는 대답
                    # 화면에 머문 채 읽기·실행·기다리기만 23걸음 하다 시간이 다 됐다.
                    w.focus = sg["word"]
                    action, planned_steps, plan_origin = habit_, [], "unplanned"
                    sg["still"] = 0
                    sg["restarts"] = sg.get("restarts", 0) + 1
                    st_ = self._practice()
                    st_["restarts"] = st_.get("restarts", 0) + 1
                    self._clog(f"🔁 '{sg['word']}': 몇 걸음째 그대로라 늘 하던 길({self._WAY_KO.get(habit_, habit_)})로 다시 시작")
                else:
                    new = self._try_new_method(action)
                    if new != action:
                        action, planned_steps, plan_origin = new, [], "unplanned"
            if avoid_ and action in avoid_ and not stepping:
                # 이번에는 늘 하던 길을 안 쓰기로 했다: 다른 걸 해 본다(헤매고 넘어지며 다른 길을 익힘)
                action = random.choice([a for a in ACTIONS if a not in avoid_ and a != "wait"])
                planned_steps, plan_origin = [], "unplanned"
            if computer and sg.get("word") and not stepping:
                self._chunk_start(sg, action, avoid_)
            if computer and action == "ask" and not getattr(self, "_why_asking", None):
                asked_ = self._ask_who(w, action)              # 누구에게 물을까(그 사람이 알 것 같나)
                if asked_ != action:                           # 묻지 않고 직접 찾기로: 세운 계획은 버림
                    if avoid_ and asked_ in avoid_ and not stepping:
                        # 이번엔 늘 하던 길(찾기)을 안 쓰기로 했다: 직접 찾더라도 다른 길로(전에는 여기서 찾기로 바뀌었다)
                        asked_ = random.choice([a for a in ACTIONS if a not in avoid_ and a not in ("wait", "ask")])
                    action, planned_steps, plan_origin = asked_, [], "unplanned"
            forecast = self.experience_forecasts()[action]
        finally:
            self._frozen_choice = None
        guess = tuple(forecast["prediction"]) if forecast["prediction"] is not None else None
        prev=self.last_signal
        years=self.lived/TICKS_PER_YEAR
        world_before = w.action_state() if injected is None else None
        effect_prediction = self.action_effect_prediction(action, world_before)
        if computer:
            self._where_before = (getattr(w.screen, "title", None), w.focus)
            self._source_before = getattr(w.screen, "source", None)
            self._node_before = self._node_of(w.screen)
            self._names_before = [n for n in (w.screen.resolve(t) for t in w.screen.visible()) if n]
            # 누른 것: 마음에 둔 것이 화면에 있으면 그것, 없으면 맨 앞 것(누르기가 그렇게 고른다) — 지도에 '이걸 누르니 저리
            # 갔다'를 적을 때 쓴다(도착한 화면 제목만 보고 짐작하면 '귀국'·'귀국.txt'처럼 이름이 겹칠 때 엉뚱한 걸 적는다)
            self._pressed_before = (w.focus if w.focus in self._names_before
                                    else (self._names_before[0] if self._names_before else None))
        if computer and action == "ask":
            # 묻기는 말로 한다: 배운 질문 틀로 묻는 말을 만든다(모르면 단어만)
            why = getattr(self, "_why_asking", None)
            if why and w.focus == why["word"]:
                w.ask_text, self._asked_frame = self._compose_question(w.focus, frame=why["frame"])
            else:
                w.ask_text, self._asked_frame = self._compose_question(w.focus)
        actual,reward,heard_word,heard_lang=w.step(action, prev, years)
        actual = tuple(actual)

        world_after = w.action_state() if injected is None else None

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
        if computer and injected is None:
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

        # 2+3단계 학습: 방금 (상황,행동)을 흔적에 남기고,
        # 보상이 오면 최근 행동들에 시간차로 공을 나눈다(가까운 과거일수록 크게).
        if prev is not None:
            self.trace.append((prev, action))
        if w.legacy_reward_enabled and prev is not None:
            self.reward_sum+=reward; self.reward_n+=1
            self.recent_reward.append(reward)
        if w.legacy_reward_enabled and reward>0 and self.trace:
            for i,(s,a) in enumerate(reversed(self.trace)):
                credit=reward*(0.6**i)          # i=0 방금행동, 멀수록 감쇠
                # 안전: 상태 dict에 행동 키가 없어도 터지지 않게(항상 모든 행동 보장)
                if a not in self.qn[s]: self.qn[s][a]=0
                if a not in self.q[s]:  self.q[s][a]=0.0
                self.qn[s][a]+=1; n=self.qn[s][a]
                self.q[s][a]=self.q[s][a]+(credit-self.q[s][a])/n
        if w.legacy_reward_enabled and prev is not None:
            self._bin_sum += reward
            self._bin_n += 1
            if self._bin_n >= self._bin_size:
                yrs = round(self.lived / TICKS_PER_YEAR, 2)
                self.growth_curve.append([yrs, round(self._bin_sum / self._bin_n * 100, 1)])
                if len(self.growth_curve) > 300:
                    self.growth_curve = self.growth_curve[-300:]
                self._bin_sum = 0.0
                self._bin_n = 0

        # Learn associations only from available sensory evidence, never catalogue IDs.
        # Learn from the observed simulator signal, excluding cached media features.
        self._learn_sensory_context(set(actual) - set(features))
        if features and heard_word is not None and heard_lang is not None:
            # Same reference and speech pairing is one piece of evidence, not
            # independent encounters. Unknown adapter sources retain legacy behavior.
            key = json.dumps([features, media_sources, heard_lang, heard_word], ensure_ascii=False)
            fresh = not reference_media or key not in self.media_reference_keys
            if reference_media:
                self.media_reference_keys[key] = True
            if fresh:
                self.sensory_word_experiences.append({"features": list(features),
                "word": heard_word, "lang": heard_lang, "tick": self.lived + 1,
                "vision_source": w.last_vision_source,
                "audio_source": w.last_audio_source})
        self.words_known=self._count_known()  # legacy knowledge, not new sensory hypotheses
        # Legacy role-tagged sentence generator is not a sensory observation.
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
            "reward":float(reward) if w.legacy_reward_enabled else None,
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
            "vision":list(w.last_vision) if injected is None and w.last_vision else None,
            "audio":list(w.last_audio) if injected is None and w.last_audio else None,
            "source":"simulated_environment" if injected is None else "injected",
            "executed_action": action if injected is None else None,
            "world_before": world_before, "world_after": world_after,
            "action_effect_prediction": effect_prediction,
            "action_effect_correct": {f: p["prediction"] == str(world_after[f]) for f,p in effect_prediction.items() if p["prediction"] is not None},
            "prediction_before_action": list(guess) if guess is not None and injected is None else None,
            "prediction_correct": set(guess) == set(actual) if guess is not None and injected is None else None,
            "vision_source":w.last_vision_source if injected is None and w.last_vision else None,
            "audio_source":w.last_audio_source if injected is None and w.last_audio else None,
            "word_source":"simulated_environment_speech" if injected is None and heard_word else None,
        })
        if computer:
            self.episodes[-1]["environment"] = "computer:" + getattr(w.source, "kind", "?")
            self.episodes[-1]["focus"] = w.focus
            self.episodes[-1]["screen_title"] = w.screen.title
            if goal_steps:
                self.episodes[-1]["experiential_plan"]["goal"] = self.current_goal.get("word")
        self._remember(self.episodes[-1])
        self.last_signal=actual; self.last_action=action; self.lived+=1
        if computer:
            self._after_computer_step(w, action)
        if status=="hit": self.last_feeling="안정"
        elif first: self.last_feeling="호기심"
        elif status=="miss": self.last_feeling="어긋남"
        else: self.last_feeling="덤덤"

        return {"t":self.lived,"seen":list(actual),
                "guess":list(guess) if guess else None,"status":status,
                "action":action,"reward":reward if w.legacy_reward_enabled else None,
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
    def attr_of(self, obj):
        """아기가 이 사물에 대해 경험한 속성(가장 자주 함께 온 것)."""
        if obj in self.obj_attr and self.obj_attr[obj]:
            return max(self.obj_attr[obj], key=self.obj_attr[obj].get)
        return None
    def speak_object(self, obj):
        """아기가 사물을 '소리내어' 말한다. 들었던 청각 특징으로 wav를 만든다.
           안 배운 사물/시각청각 없으면 옹알이. 반환: wav bytes 또는 None."""
        if not HAS_AUDIO:
            return None
        # 이 사물을 들었던 청각 특징(환경 캐시)
        feat = None
        try:
            feat = self.world.audio_cache.get(obj)
        except Exception:
            feat = None
        try:
            return audio.speak(list(feat) if feat else None)
        except Exception:
            return None
    def hear_sentence_3(self, lang, seq):
        """세 단어 문장을 듣고 역할 순서를 배운다. seq=[(단어,역할),...]"""
        seq = tuple(seq)
        if not seq or any(not isinstance(w, str) or not isinstance(r, str) or not w or not r for w, r in seq):
            raise ValueError("invalid annotated sentence")
        self.sentence_experiences.setdefault(lang, []).append([list(pair) for pair in seq])
        roles = tuple(r for _, r in seq)
        self.syntax3[lang][roles] += 1
        for word, role in seq:
            self.role_words[lang][role][word] += 1
        self.sentences_heard += 1

    def make_sentence_3_learned(self, lang="ko"):
        """Recall a whole reported utterance, not an invented semantic relation."""
        episodes = self.sentence_experiences.get(lang, [])
        if not episodes:
            return None
        return tuple(word for word, role in self.world.rng.choice(episodes))

    def _utterance_context(self):
        # Only the immediately preceding executed observation is eligible.
        if not self.episodes:
            return None
        e = self.episodes[-1]
        if (e.get("source") != "simulated_environment" or e.get("tick") != self.lived
                or e.get("executed_action") not in ACTIONS):
            return None
        # e["after"] excludes reference-media features, so it is the simulator context.
        return {"source": e["source"], "tick": e["tick"],
                "action": e["executed_action"], "signal": list(e["after"])}

    def _record_pair(self, lang, w1, w2, source):
        self._require_valid_learning_state()
        if any(not isinstance(x, str) or not x.strip() for x in (lang, w1, w2)):
            raise ValueError("invalid utterance")
        self.pair_experiences.append({"lang": lang, "words": [w1, w2],
                                      "source": source, "tick": self.lived,
                                      "context": self._utterance_context()})
        self.syntax[lang][w1][w2] += 1
        self.sentences_heard += 1
        return self.syntax[lang][w1][w2]

    def hear_sentence(self, lang, w1, w2):
        self._record_pair(lang, w1, w2, "reported_utterance")

    def pair_candidates(self, start_word, lang="ko"):
        # Legacy aggregate counts remain stored, but lack event provenance.
        candidates = {}
        for event in self.pair_experiences:
            if event["lang"] == lang and event["words"][0] == start_word:
                candidates.setdefault(event["words"][1], []).append(dict(event, words=list(event["words"])))
        return candidates

    def make_sentence(self, start_word, lang="ko"):
        return self._make_sentence_raw(start_word, lang)

    def make_sentence_3(self, lang="ko"):
        return self.make_sentence_3_learned(lang)

    def _make_sentence_raw(self, start_word, lang="ko"):
        candidates = self.pair_candidates(start_word, lang)
        if not candidates:
            return (start_word,)
        context = self._utterance_context()
        if context:
            # Contextual recall, not a claim that speech caused the outcome.
            scores = {}
            for word, events in candidates.items():
                matches = [self.sensory_similarity(context["signal"], c["signal"])
                           for e in events if (c := e.get("context"))
                           and c.get("source") == context["source"]
                           and c.get("action") == context["action"]]
                scores[word] = max(matches, default=0.0)
            if any(scores.values()):
                return (start_word, self.world.rng.choices(sorted(scores),
                    weights=[scores[w] for w in sorted(scores)], k=1)[0])
        return (start_word, self.world.rng.choice(sorted(candidates)))

    def correct_sentence(self, w1, w2, lang="ko"):
        return self._record_pair(lang, w1, w2, "explicit_human_correction")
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

    def hear_and_react(self, word):
        self.lock.acquire()
        try:
            return self._hear_and_react(word)
        finally:
            self.lock.release()
    def _hear_and_react(self, word):
        """사람이 단어를 주면 그 단어가 가리키는 사물을 떠올린다.
           지시어(그거/it/それ 등)면 최근 기억(working memory)에서 떠올린다.
           사물을 떠올리면 그 사물을 단기 기억에 쌓는다(맥락)."""
        if not hasattr(self, "working_memory"):
            from collections import deque
            self.working_memory = deque(maxlen=5)   # 최근 나온 사물들(맥락)
        # 지시어 목록(다국어). 받침 붙은 형태(그것을/그걸)도 처리.
        DEICTIC = ("그거","그것","이거","이것","저거","저것","그걸","이걸",
                   "it","that","this","これ","それ","あれ")
        w = word.strip()
        base = w
        for josa in ("을","를","이","가","은","는","과","와"):
            if base.endswith(josa) and len(base) > 1:
                base = base[:-1]; break
        if base in DEICTIC or w in DEICTIC:
            # 지시어 → 가장 최근 사물을 떠올린다
            if self.working_memory:
                recalled = self.working_memory[-1]
                return recalled, -1, "deictic"   # n=-1: 기억에서 떠올림 표시
            return None, 0, None
        # 일반 단어 → 평소대로 사물 떠올리기
        best=None; bestn=0; best_lang=None
        for obj, langs in self.word_link.items():
            for lang, words in langs.items():
                n=words.get(word,0)
                if n>bestn: bestn=n; best=obj; best_lang=lang
        if best is not None:
            self.working_memory.append(best)   # 맥락에 쌓기
        else:
            # 모른다! 호기심 — "이게 뭐지?" 하고 궁금한 것 목록에 담아둔다.
            self._wonder(word)
        return best, bestn, best_lang

    def _wonder(self, thing):
        """모르는 것을 만나면 궁금해한다. 궁금한 것 목록에 담고 횟수를 센다.
           (자주 만나는 모르는 것일수록 더 궁금해진다 = 우선 배운다.)"""
        if not hasattr(self, "curiosity"):
            self.curiosity = {}            # 모르는 것 -> 만난 횟수(궁금한 정도)
        if not thing or not thing.strip():
            return
        self.curiosity[thing] = self.curiosity.get(thing, 0) + 1

    def what_im_curious(self, top=10):
        """지금 가장 궁금한 것들(자주 만난 모르는 것 순). 호기심 목록."""
        c = getattr(self, "curiosity", {})
        return sorted(c.items(), key=lambda x: -x[1])[:top]

    def respond(self, word):
        self.lock.acquire()
        try:
            return self._respond(word)
        finally:
            self.lock.release()
    def chat(self, text):
        """대화: 아는 건 아기가 배운 걸로 답하고, 모르는 건 인터넷을 검색해서
           알려준다. LLM처럼 통째로 아는 척이 아니라 — 알거나/찾아보거나(사람처럼).
           반환: {say, source, mind}."""
        if SETTINGS.get('world') == 'computer':
            got = self._computer_chat(text)
            if got is not None:
                return got
        with self.lock:
            r = self._respond(text)
        mind = r.get("mind", "")
        say = r.get("say", "…")
        # 아는 것으로 답했으면 그대로
        if "모르는 것" not in mind:
            return {"say": say, "source": "배운 것", "mind": mind}
        # 모르는 것 → 인터넷 검색해서 알려준다(사람이 모르면 찾아보듯)
        w = (text or "").strip()
        w = w.split()[-1] if " " in w else w
        if not (SETTINGS.get('real_search') or SETTINGS.get('real_translation')
                or SETTINGS.get('real_image')):
            return {"say": say + " (검색이 꺼져 있어 못 찾아봤어 — ⚙설정에서 검색을 켜줘)",
                    "source": "모름(검색 꺼짐)", "mind": mind}
        try:
            with self.lock:
                info = self._search_and_learn(w)
            summ = ((info or {}).get("summary") or "").strip()
            src = (info or {}).get("source") or "인터넷"
            err = (info or {}).get("error")
            if summ:
                return {"say": f"나도 잘 몰랐는데 찾아봤어. {summ[:400]}",
                        "source": src, "mind": "모르는 것 → 검색해서 알려줌"}
            elif err:
                return {"say": f"'{w}' 찾아보려는데 잘 안 됐어. ({err[:80]})",
                        "source": src, "mind": "검색 시도했지만 실패"}
            else:
                return {"say": f"'{w}' 찾아봤는데 확실한 내용을 못 가져왔어.",
                        "source": src, "mind": "검색했지만 내용 없음"}
        except Exception as e:
            return {"say": f"찾아보다 문제가 생겼어: {type(e).__name__}",
                    "source": "오류", "mind": str(e)[:80]}

    def _respond(self, word):
        """진짜 대화: 한 마디를 받아 응답한다.
           유창한 가짜가 아니라 '어눌해도 진짜' — 아는 것만 말하고, 모르면
           되묻고, 모순되면 의심하고, 맥락을 잇는다.
           반환: {말, 속마음(왜 그렇게 답했나)}."""
        w = (word or "").strip()
        if not w:
            return {"say": "...", "mind": "들은 게 없음"}
        # (35·45) 문장으로 말하면: 거기서 배우고, 어긋나면 되묻는다
        if " " in w:
            _st = self._learn_from_statement(w)
            if _st: return _st
        obj, strength, lang = self.hear_and_react(w)
        # (43) 상대가 말한 것 기억
        if not isinstance(getattr(self,"partner_said",None), dict): self.partner_said={}
        self.partner_said[w]=self.partner_said.get(w,0)+1
        _again = self.partner_said[w]>=3
        # (18) 대화 주제 기억 — 아까 얘기와 이어주기
        if not isinstance(getattr(self,"talk_topics",None), list): self.talk_topics=[]
        _extra_parts=[]
        if obj is not None:
            _isa=getattr(self,"isa",{})
            for _prev in reversed(self.talk_topics[-5:]):
                if _prev!=obj and _isa.get(_prev) and _isa.get(_prev)==_isa.get(obj):
                    _extra_parts.append(f"아까 {_prev} 얘기했지 — {obj}도 {self._j(_isa[obj],'이야','야')}.")
                    break
            self.talk_topics.append(obj)
            if len(self.talk_topics)>20: del self.talk_topics[:len(self.talk_topics)-20]
            # (34) 비유로 아는 것이면 곁들임
            _m=getattr(self,"metaphors",{}) or {}
            if obj in _m:
                _extra_parts.append(f"사람들은 {self._j(obj,'을','를')} {_m[obj].get('처럼')}처럼 말하기도 해.")
            # (44) 감정이라고 '배운' 것이면 공감 — 내 기분 경험으로
            try:
                _cc=self.concept_of(obj)
                if _cc.get("종류") and ("감정" in str(_cc.get("종류"))):
                    _extra_parts.append("그건 감정이구나. 나도 기분이 좋을 때랑 별로일 때가 있어.")
            except Exception: pass
            # (47) 겪은 기분에서 나온 좋아/싫어
            _fl=self.my_feeling(obj)
            if _fl=="좋아": _extra_parts.append(f"나는 {obj} 좋아 — 겪을 때 기분이 좋았거든.")
            elif _fl=="별로": _extra_parts.append(f"나는 {obj}는 좀 별로야.")
            # (37) 형제 개념에서 옮겨온 추측 — 확신 강도까지 붙여 말한다
            _tg=self.transfer_guess(obj)
            if _tg:
                _g0=_tg[0]
                _extra_parts.append(f"({_g0['확신']}: {_g0['추측']} — {_g0['근거']})")
        if _again: _extra_parts.append("이거 자주 물어보네!")
        _extra=(" "+" ".join(_extra_parts)) if _extra_parts else ""

        # 1) 모르는 것 → 솔직히 모른다 하고 되묻는다 (지어내지 않음)
        if obj is None:
            self._wonder(w)
            return {"say": f"'{w}'? 그게 뭐야?",
                    "mind": "모르는 것 — 지어내지 않고 되물음"}

        # 2) 아는 것 → 아는 걸 보탠다 (추론/분류 활용)
        key = obj
        # 분류를 알면: "아, X? 그건 ~이야"
        thoughts = self.say_thought(key, lang="ko") if hasattr(self, "say_thought") else []
        # 모순(의심) 중이면 솔직히 헷갈린다고
        doubting = key in getattr(self, "doubts", {})
        # 인과를 알면 곁들임
        why = self.why(key) if hasattr(self, "why") else []

        ko_name = self.world.objects.get(key, {}).get("ko", key)
        if doubting:
            conf = " 아니면 ".join(self.doubts[key])
            return {"say": f"음… {ko_name}? 그게 {conf} 중 뭔지 헷갈려.",
                    "mind": "모순을 알아챔 — 확신 안 하고 의심"}
        if thoughts:
            t = thoughts[0]["sentence"]
            return {"say": f"아, {ko_name}? {t}.{_extra}",
                    "mind": f"아는 것 + 추론을 보탬 ({thoughts[0]['because']})"}
        if why:
            return {"say": f"{ko_name}? 그건 {why[0]['because']} {why[0]['how']} 그래.{_extra}",
                    "mind": "아는 인과를 보탬"}
        # 분류·인과는 모르지만 사물은 앎 → 솔직히 거기까지만
        return {"say": f"응, {ko_name} 알아.{_extra}",
                "mind": "사물은 알지만 더는 모름 — 아는 만큼만 말함"}

    def concept_of(self, obj):
        """한 사물에 흩어진 갈래를 하나의 '개념 덩어리'로 묶는다.
           이름·보임·들림·속성·하는일(연어)·종류(분류)·관련을 한꺼번에."""
        c = {"개념": obj, "이름": {}, "보임": None, "들림": None,
             "속성": None, "하는일": [], "종류": None, "관련": []}
        # 1) 여러 언어 이름
        langs = self.world.objects.get(obj, {})
        c["이름"] = dict(langs) if isinstance(langs, dict) else {}
        # 2) 보이는 모습(시각특징)
        _v2 = self.world.vision_cache.get(obj) if hasattr(self.world,"vision_cache") else None
        if _v2 and _v2 != "_pending":
            c["보임"] = _v2
        # 3) 들리는 소리(청각특징)
        if hasattr(self.world, "audio_cache") and obj in self.world.audio_cache:
            c["들림"] = self.world.audio_cache[obj]
        # 4) 속성(의미범주)
        if hasattr(self.world, "obj_attr"):
            # (6) 속성도 '겪어서' — 여러 번 함께 겪은 속성만 확실히 안다 (사전 주입 아님)
            _mine = getattr(self, "obj_attr", {}).get(obj)
            if _mine:
                _ba = max(_mine.items(), key=lambda x: x[1])
                c["속성"] = _ba[0] if _ba[1] >= 2 else None
        # 5) 하는 일 — 이 사물이 목적어로 어울리는 동사들(물→마시다)
        for lang, colloc in getattr(self.world, "colloc_by_lang", {}).items():
            for verb, objs in colloc.items():
                if obj in objs and verb not in c["하는일"]:
                    c["하는일"].append(verb)
        # 6) 종류(분류, isa)
        c["종류"] = getattr(self, "isa", {}).get(obj)
        # 7) 관련된 것들(크롤링 연결)
        c["관련"] = getattr(self, "relations", {}).get(obj, [])
        # 8) (33) 추상/구체 — 규칙 딱지가 아니라 아이가 '겪은 사실'에서 스스로 안다:
        #    · 볼 때마다 모습이 일정하면(사과) → 실체가 있다 = 구체
        #    · 볼 때마다 제각각이거나, 본 적이 없는데 말·글에서만 나오면(사랑) → 추상
        c["다른나라말"] = self.my_translations(obj)
        _g = (getattr(self, "grounding", {}) or {}).get(obj, {})
        _sights = (getattr(self.world, "sightings", {}) or {}).get(obj, [])
        if not _sights:
            # 재시작하면 world는 비니, 겪음 장부에 남긴 모습들로 판단(영구 기억)
            _sights = [tuple(str(x).split("~")) for x in (_g.get("모습들") or [])]
        c["모습들"] = len(_sights)
        c["감각경험"] = _g or None
        _steady = None
        if len(_sights) >= 2:
            _ps=[]
            for _i in range(len(_sights)):
                for _j in range(_i+1, len(_sights)):
                    _sa,_sb=set(_sights[_i]),set(_sights[_j])
                    _ps.append(len(_sa&_sb)/max(1,len(_sa|_sb)))
            _avg=sum(_ps)/len(_ps)
            _steady = _avg >= 0.5
        _seen = _g.get("본적", 0); _textonly = _g.get("글자로만", 0)
        if _steady is True:
            c["추상"] = False; c["모습"] = "볼 때마다 비슷 — 실체 있음"
        elif _steady is False:
            c["추상"] = True;  c["모습"] = "볼 때마다 제각각 — 잡히는 모습 없음"
        elif _seen == 0 and (_textonly > 0 or c["종류"] or c["관련"]):
            c["추상"] = True;  c["모습"] = "본 적 없음 — 말·글로만 만남"
        elif _seen > 0:
            c["추상"] = False; c["모습"] = "본 적 있음"
        else:
            c["추상"] = None;  c["모습"] = "아직 모름"
        return c

    def find_analogy(self, word):
        """34번(비유의 씨앗): 관계 구조가 닮은 개념을 찾는다.
           진짜 은유 이해는 아니고, '같은 상위로 분류되거나 같은 관계를 가진 것'을
           찾아 'A는 B와 비슷하다'의 재료를 만든다.
           예) 공룡·악어가 둘 다 (부분-전체)→파충류 이면 '공룡은 악어와 비슷하다'.
        """
        isa = getattr(self, "isa", {})
        web = getattr(self, "concept_web", {})
        similar = []
        my_up = isa.get(word)
        my_rels = set(self._web_pairs(word))
        for other in set(list(isa.keys()) + list(web.keys())):
            if other == word:
                continue
            reasons = []
            if my_up and isa.get(other) == my_up:
                reasons.append(f"둘 다 {my_up}")
            common = my_rels & set(self._web_pairs(other))
            for kind, tgt in common:
                reasons.append(f"둘 다 {tgt}{'의 일부' if kind=='부분-전체' else '와 관계'}")
            if reasons:
                similar.append({"other": other, "why": ", ".join(reasons[:2])})
        return similar[:8]

    def invent_metaphor(self, word=None, top=5):
        """(34 심화) 아무도 안 알려줘도 아기가 스스로 은유를 '만든다'.
           learn_isa는 '누가 시간은 돈이다라고 말해줬을 때' 알아듣는 수동 방식.
           이건 반대로 — 아는 개념들을 스스로 훑어 '분류는 다른데 하는 일이
           겹치는 짝'을 먼저 발견해 은유 후보로 내놓는다.
           예) 시간과 돈은 분류(isa)가 다른데 둘 다 '쓰다·아끼다'와 같이 쓰임
               → 아기가 스스로 "시간은 돈 같은 거네"라고 만들어봄.
           규칙 딱지가 아니라 '겪은 연어(_shared_verbs)'에서만 나온다."""
        isa = getattr(self, "isa", {}) or {}
        # 후보 단어: 분류를 아는 것들(비교의 기준이 있어야 함)
        pool = [w for w in isa.keys() if isa.get(w)]
        made = []
        seen_pairs = set()
        targets = [word] if word else pool
        for a in targets:
            if a not in isa or not isa.get(a):
                continue
            for b in pool:
                if b == a:
                    continue
                pair = tuple(sorted((a, b)))
                if pair in seen_pairs:
                    continue
                # 이미 (말해줘서든 스스로든) 아는 은유면 건너뜀
                _m = getattr(self, "metaphors", {}) or {}
                if a in _m and _m[a].get("처럼") == b:
                    continue
                # 조건 1: 분류가 서로 다르고, 같은 갈래도 아니어야(진짜 이질적)
                if isa.get(a) == isa.get(b):
                    continue
                if self._same_branch(a, b):
                    continue
                # 조건 2: 그런데 '같이 쓰는 동사'가 2개+ 겹친다 → 은유의 씨앗
                shared = self._shared_verbs(a, b)
                if len(shared) >= 2:
                    seen_pairs.add(pair)
                    made.append({
                        "말": a, "처럼": b,
                        "왜": f"{a}과(와) {b}은(는) 서로 다른 것({isa.get(a)}·{isa.get(b)})"
                              f"인데 둘 다 {'·'.join(shared[:3])}와(과) 같이 쓰여서",
                        "같이쓰는말": shared[:4],
                    })
                    if len(made) >= top:
                        break
            if len(made) >= top:
                break
        # 발견한 은유를 metaphors에 저장(말해준 것과 구분: 스스로 발견 표시)
        if not isinstance(getattr(self, "metaphors", None), dict):
            self.metaphors = {}
        for mm in made:
            if mm["말"] not in self.metaphors:
                self.metaphors[mm["말"]] = {
                    "처럼": mm["처럼"], "같이쓰는말": mm["같이쓰는말"],
                    "스스로발견": True,
                }
        return made[:top]

    def understand(self, obj):
        """개념을 '안다'고 말할 수 있는지 — 갈래가 몇 개나 묶였나.
           단어만 알면 얕고, 여러 갈래가 묶일수록 깊이 이해한 것."""
        c = self.concept_of(obj)
        depth = 0
        if len(c["이름"]) >= 1: depth += 1     # 이름을 안다
        if c["보임"]: depth += 1               # 어떻게 생겼는지
        if c["들림"]: depth += 1               # 어떤 소리인지
        if c["속성"]: depth += 1               # 어떤 종류의 것인지
        if c["하는일"]: depth += 1             # 무엇과 함께 쓰는지
        if c["종류"]: depth += 1               # 무엇의 한 종류인지
        if c["관련"]: depth += 1               # 무엇과 관련되는지
        levels = ["전혀 모름","글자만","조금","어느정도","꽤","깊이","아주 깊이","완전히"]
        return {"obj": obj, "이해깊이": depth, "수준": levels[min(depth, 7)],
                "묶인 갈래": [k for k in ["이름","보임","들림","속성","하는일","종류","관련"]
                            if c.get(k)]}

    def set_own_goals(self, top=3):
        """스스로 목표 정하기 (능동적 호기심). 누가 안 던져줘도, 자기 지식
           상태를 보고 '더 팔 곳'을 스스로 고른다.
           ※ 진짜 의지가 아니라, 아는 것과 모르는 것의 틈을 찾는 규칙.
           목표에는 '종류'(무엇을 하려는가)가 붙고, 한 번 세운 목표는 기억해
           두어 이미 이룬 것은 새 목표에서 뺀다(같은 자리 맴돌지 않게)."""
        rel = getattr(self, "relations", {})
        isa = getattr(self, "isa", {})
        explored = getattr(self, "explored", set())
        if not hasattr(self, "goal_log"):
            self.goal_log = {}   # {대상: {"종류","이룸"}} — 세운 목표를 기억
        scores = {}   # {대상: (점수, 이유, 종류)}
        # 규칙 1: 여러 곳에서 연결됐는데 아직 안 판 것(관심이 모이는 곳)
        mention = {}
        for src, links in rel.items():
            for w in links:
                mention[w] = mention.get(w, 0) + 1
        for w, cnt in mention.items():
            if w not in explored and cnt >= 2:
                scores[w] = (cnt * 2, f"여러 곳({cnt})에서 나오는데 안 알아봄", "알아내기")
        # 규칙 2: 분류는 아는데 그 위를 모르는 것(사슬이 끊긴 곳)
        for w, up in isa.items():
            if up not in isa and up not in explored:
                prev = scores.get(up, (0, "", "알아내기"))
                scores[up] = (prev[0] + 3, "분류는 아는데 그 위를 모름", "알아내기")
        # 규칙 3: 자주 마주친 궁금한 것
        for w, cnt in getattr(self, "curiosity", {}).items():
            if w not in explored:
                prev = scores.get(w, (0, "", "알아내기"))
                scores[w] = (prev[0] + cnt, prev[1] or "자주 마주침", prev[2])
        # 규칙 4: 모순이 걸린 것 — '확인하기' 목표(먼저 풀어야 믿음이 안 흔들림)
        for w, cand in (getattr(self, "doubts", {}) or {}).items():
            n_cand = len(cand) if hasattr(cand, "__len__") else 1
            prev = scores.get(w, (0, "", ""))
            scores[w] = (prev[0] + 4 + n_cand, "모순이 걸려 어느 쪽이 맞는지 확인 필요", "확인하기")
        # 이미 이룬(충분히 판) 목표는 뺀다 — 같은 자리 맴돌지 않게
        for w in list(scores.keys()):
            if self.goal_log.get(w, {}).get("이룸"):
                del scores[w]
        goals = sorted(scores.items(), key=lambda x: -x[1][0])[:top]
        out = []
        for w, (sc, why, kind) in goals:
            self._wonder(w)   # 스스로 궁금증에 올린다
            self.goal_log[w] = {"종류": kind, "이룸": False}   # 세운 목표를 기억
            # 이미 어느 정도 알게 됐으면 그 목표는 '이룸'으로 표시(다음엔 안 고름)
            try:
                if self.understand(w).get("이해깊이", 0) >= 4:
                    self.goal_log[w]["이룸"] = True
            except Exception:
                pass
            out.append({"goal": w, "why": why, "kind": kind, "score": sc})
        return out

    def pursue_goals(self, depth=2):
        self.lock.acquire()
        try:
            return self._pursue_goals(depth=depth)
        finally:
            self.lock.release()
    def _pursue_goals(self, depth=2):
        """스스로 목표를 정하고 직접 파고든다(능동 학습 한 바퀴)."""
        goals = self.set_own_goals()
        if not goals:
            return {"goals": [], "learned": []}
        learned = self.explore_curiosity(max_items=3, depth=depth)
        return {"goals": goals,
                "learned": [(t, info.get("summary")) for t, info in learned]}

    def explore_curiosity(self, max_items=3, depth=1):
        self.lock.acquire()
        try:
            return self._explore_curiosity(max_items=max_items, depth=depth)
        finally:
            self.lock.release()
    def _explore_curiosity(self, max_items=3, depth=1):
        """호기심: 궁금한 것을 스스로 크롤링해서 배우고, 거기 연결된 것들을
           또 궁금해하며 꼬리에 꼬리를 물고 뻗어나간다(depth만큼).
           ※ 진짜 크롤링은 네 컴퓨터에서(인터넷). AI 작업환경은 위키백과 막힘.
           반환: 배운 것들 [(궁금했던것, 정보), ...]."""
        if not hasattr(self, "curiosity") or not self.curiosity:
            return []
        if not hasattr(self, "explored"):
            self.explored = set()    # 이미 찾아본 것(무한 반복 방지)
        learned = []
        last_error = None
        frontier = [t for t, _ in self.what_im_curious(max_items)]
        for d in range(max(1, depth)):
            next_frontier = []
            for thing in frontier:
                if thing in self.explored:
                    continue
                info = self._search_and_learn(thing)
                if info and info.get("error"):
                    last_error = info["error"]      # 왜 안 됐는지 기억
                if info and (info.get("summary") or info.get("links") or info.get("langs")):
                    self.explored.add(thing)
                    learned.append((thing, info))
                    self.curiosity.pop(thing, None)
                    # 호기심으로 배운 단어를 환경에 추가한다 → 이후 살아갈 때
                    # 이 단어로도 문장을 듣고 어순·조사(문법)를 같이 배운다.
                    try:
                        w = self.world
                        if thing not in w.objects:
                            w.objects[thing] = {}
                        w.objects[thing].setdefault("ko", thing)
                        # 번역으로 알게 된 다른 언어 이름도 환경에 단다
                        for lg, word in (info.get("langs") or {}).items():
                            w.objects[thing][lg] = word
                        if hasattr(w, "nouns") and thing not in w.nouns:
                            w.nouns.append(thing)
                        # 아기도 이 단어-경험을 연결(말로 쓸 수 있게)
                        self.teach(thing, thing, lang="ko", times=1)  # 물어봐서 한 번 들음 — 세상에서 다시 겪으며 굳는다
                        # 동사 짝 붙이기: 이 단어에 어울리는 동사를 연어사전에서 찾아
                        # colloc에 넣는다 → 이후 이 단어로 문장을 만들고 어순을 배운다.
                        try:
                            from kollocate import Kollocate
                            if not hasattr(self, "_kollo"):
                                self._kollo = Kollocate()
                            cols = self._kollo(thing)
                            verbs = []
                            for pos, c in cols.items():
                                if "verb" in c:
                                    verbs = [v + "다" for v, _ in c["verb"][:5]]
                                break
                            ko = w.colloc_by_lang.setdefault("ko", {})
                            for vb in verbs:
                                ko.setdefault(vb, [])
                                if thing not in ko[vb]:
                                    ko[vb].append(thing)
                        except Exception:
                            pass
                    except Exception:
                        pass
                    # 연결을 지식 그래프에 저장(추론의 재료): thing → 연결된 것들
                    if not hasattr(self, "relations"):
                        self.relations = {}
                    self.relations.setdefault(thing, [])
                    for link in info.get("links", []):
                        if link not in self.relations[thing]:
                            self.relations[thing].append(link)
                    # 설명에서 분류(~은 ~이다)를 배운다 — 정확한 추론의 재료
                    self.learn_isa(thing, info.get("summary"))
                    self.learn_cause(thing, info.get("summary"))
                    # 6단계(진짜 이해): 관계망도 배운다 (부분-전체·가짐·반대·인과)
                    self.learn_relation(thing, info.get("summary"), source=info.get("source"))
                    # (겪음 장부) 이건 '글자·설명으로만' 만난 것 — 추상 발견의 재료(33)
                    if not isinstance(getattr(self,"grounding",None), dict): self.grounding={}
                    _g2=self.grounding.setdefault(thing,{"본적":0,"들은적":0,"글자로만":0,"기분합":0.0,"기분n":0})
                    _g2["글자로만"]=_g2.get("글자로만",0)+1
                    # 꼬리물기: 페이지에서 연결된 것들을 또 궁금해한다
                    for link in info.get("links", []):
                        if link not in self.explored and not self._already_know(link):
                            self._wonder(link)
                            next_frontier.append(link)
            # 다음 깊이에서 탐험할 것(연결된 것 중 일부)
            frontier = next_frontier[:max_items]
            if not frontier:
                break
        self.last_explore_error = last_error   # 검색이 왜 안 됐는지(화면 표시용)
        return learned

    def _already_know(self, word):
        """이 단어를 이미 아는가(환경 사물이거나 단어로 연결됨)."""
        for obj, langs in self.word_link.items():
            for lang, words in langs.items():
                if word in words:
                    return True
        return False

    def infer(self, start, max_depth=3):
        """추론 1단계: 연결을 타고 추측(관련의 관련). 확신 아님."""
        rel = getattr(self, "relations", {})
        if start not in rel:
            return []
        direct = set(rel.get(start, []))
        guesses = []
        seen = {start} | direct
        frontier = [(b, [start, b]) for b in direct]
        depth = 1
        while frontier and depth < max_depth:
            nxt = []
            for node, path in frontier:
                for c in rel.get(node, []):
                    if c in seen:
                        continue
                    seen.add(c)
                    guesses.append((c, path + [c]))
                    nxt.append((c, path + [c]))
            frontier = nxt
            depth += 1
        return guesses

    def _extract_isa(self, word, summary):
        """설명 문장에서 'word는 ... B이다'(분류, IS-A)를 뽑는다.
           'XX의 한 무리/종류'는 XX, 시공간·현상 명사는 분류로 안 침. B or None."""
        if not summary:
            return None
        import re
        not_class = {"시기","때","곳","장소","현상","상태","것","무리","가지",
                     "종류","하나","부분","모습","사실","경우","정도"}
        m = re.search(r'([가-힣]{2,})의 한 (?:종류|무리|가지)', summary)
        if m and m.group(1) not in not_class:
            return m.group(1)
        # 'A는 B이다' 또는 'A는 B다' (B는 1글자도 허용: 돈, 물 등)
        for cand in reversed(re.findall(r'([가-힣]+?)(?:이다|다)(?:\.|$|\s)', summary)):
            cand = cand.strip()
            if len(cand) >= 1 and cand not in not_class and not cand.endswith(("하", "그렇", "이렇", "저렇")):
                return cand
        return None

    def _web_pairs(self, word):
        """concept_web[word]에서 (관계종류, 상대) 쌍만 뽑아 준다.
           내부 저장은 증거({for,against,sources})를 담은 dict 리스트지만,
           기존 코드(비유·전이·stats)는 (kind,to) 쌍만 필요하므로 여기서 변환.
           반대증거가 본증거보다 많은(뒤집힌) 관계는 빼고 준다 — 지금 안 믿으니까."""
        out = []
        for e in (getattr(self, "concept_web", {}) or {}).get(word, []):
            if isinstance(e, dict):
                if e.get("for", 0) > e.get("against", 0):   # 아직 믿는 것만
                    out.append((e.get("kind"), e.get("to")))
            elif isinstance(e, (list, tuple)) and len(e) == 2:
                out.append((e[0], e[1]))   # 옛 형식(튜플)도 호환
        return out

    def _web_confidence(self, word, kind, to):
        """이 관계를 지금 '얼마나 확실히 여기는가' — 볼 때마다 증거로 다시 계산.
           고정 임계값 없음. 저장된 숫자도 아님. 언제든 흔들리고 뒤집힐 수 있다.
           많이 볼수록↑, 반대로 본 게 있으면↓. '몇 곳=사실'이 아니라
           '지금까지 겪은 증거로 이 정도 확실해 보인다'일 뿐(가짜뉴스 다수도 여기선 그냥 증거량)."""
        for e in (getattr(self, "concept_web", {}) or {}).get(word, []):
            if isinstance(e, dict) and e.get("kind") == kind and e.get("to") == to:
                f = e.get("for", 0); a = e.get("against", 0)
                if f + a == 0:
                    return 0.0
                ratio = f / (f + a)              # 본 것 vs 반대 본 것
                # 증거가 적으면 확신도 낮게(1곳만 봤으면 확신 못 함). 상한 없음.
                import math
                evidence = 1 - 1 / (1 + math.log1p(f + a))
                return round(ratio * evidence, 3)
        return 0.0

    def _web_add_evidence(self, word, kind, to, source=None, against=False):
        """관계에 증거를 '한 번 봤다'로 누적한다(덮어쓰지 않음 — 다 쌓아둔다).
           against=True면 '반대로 본' 증거. 반대가 쌓이면 _web_pairs에서 빠지고
           나중에 더 쌓이면 완전히 뒤집힌다. 상한 없음 — 계속 갱신 가능."""
        if not hasattr(self, "concept_web"):
            self.concept_web = {}
        lst = self.concept_web.setdefault(word, [])
        # 옛 튜플 형식이 섞여 있으면 dict로 승격
        for i, e in enumerate(lst):
            if isinstance(e, (list, tuple)) and len(e) == 2:
                lst[i] = {"kind": e[0], "to": e[1], "for": 1, "against": 0, "sources": []}
        for e in lst:
            if isinstance(e, dict) and e.get("kind") == kind and e.get("to") == to:
                if against:
                    e["against"] = e.get("against", 0) + 1
                else:
                    e["for"] = e.get("for", 0) + 1
                if source and source not in e.setdefault("sources", []):
                    e["sources"].append(source)
                return e
        # 처음 보는 관계
        e = {"kind": kind, "to": to,
             "for": 0 if against else 1, "against": 1 if against else 0,
             "sources": [source] if source else []}
        lst.append(e)
        return e

    def learn_relation(self, word, summary, source=None):
        """6단계(진짜 이해): 설명에서 '관계의 종류'를 뽑아 개념 관계망을 만든다.
           분류(~이다)만이 아니라 부분-전체, 가짐(속성), 반대, 인과까지.
           예) '파충류는 척추동물의 한 무리이다' → (파충류)-부분-(척추동물)
               '조류는 날개를 가진 동물이다' → (조류)-가짐-(날개)
           (가) 방식: 관계를 덮어쓰지 않고 '증거'로 누적한다(본 횟수·출처 보존).
           같은 관계종류인데 상대가 다르면 '모순' — 새 것엔 증거를, 기존 다른 것엔
           반대증거를 넣어 서로 경쟁시킨다. 임계값 없이 계속 재평가돼 뒤집힐 수 있다."""
        if not hasattr(self, "concept_web"):
            self.concept_web = {}   # word -> [증거dict]
        if not summary or not isinstance(summary, str):
            return
        import re
        rels = []
        m = re.search(r"([가-힣A-Za-z]+)의\s*(?:한\s*)?(?:무리|부분|일부|종류|구성원|갈래)", summary)
        if m: rels.append(("부분-전체", m.group(1)))
        m = re.search(r"([가-힣A-Za-z]+)(?:을|를)\s*(?:가진|가지고 있는)", summary)
        if m: rels.append(("가짐", m.group(1)))
        m = re.search(r"([가-힣A-Za-z]+)(?:와|과|의)\s*반대", summary)
        if m: rels.append(("반대", m.group(1)))
        m = re.search(r"([가-힣A-Za-z]+)\s*(?:때문|로 인해|으로 인해)", summary)
        if m: rels.append(("원인-결과", m.group(1)))
        m = re.search(r"([가-힣A-Za-z]+)의\s*(?:마지막|첫|중간)?\s*(?:시기|시대|때)", summary)
        if m: rels.append(("시기", m.group(1)))
        for kind, to in rels:
            if to == word:
                continue
            existing = self.concept_web.get(word, [])
            # 모순 검사: 같은 kind인데 다른 to가 이미 있으면, 그것엔 반대증거를 준다
            #  (서로 경쟁 — 나중에 더 많이/자주 본 쪽이 이긴다. 확정 아님)
            for e in existing:
                if isinstance(e, dict) and e.get("kind") == kind and e.get("to") != to:
                    self._web_add_evidence(word, kind, e.get("to"), source=None, against=True)
                    if not hasattr(self, "doubts"):
                        self.doubts = {}
                    # 의심 목록에도 올려 나중에 가설·검증이 다루게
                    self.doubts.setdefault(word, [])
                    for cand in (e.get("to"), to):
                        if cand and cand not in self.doubts[word]:
                            self.doubts[word].append(cand)
            # 이 관계에 '봤다' 증거 누적(출처 기록)
            self._web_add_evidence(word, kind, to, source=source, against=False)
        return rels

    def _shared_verbs(self, a, bword):
        """(34) 두 말이 '같이 쓰는 동사'가 겹치나 — 겪은 연어에서 찾는다(규칙 아님)."""
        out=[]
        try:
            ko=self.world.colloc_by_lang.get("ko",{})
            for vb,objs in ko.items():
                if a in objs and bword in objs: out.append(vb)
        except Exception: pass
        if len(out)<2:
            try:
                from kollocate import Kollocate
                if not hasattr(self,"_kollo"): self._kollo=Kollocate()
                def vset(w):
                    s=set()
                    for pos,c in self._kollo(w).items():
                        for v,_ in c.get("verb",[])[:12]: s.add(v)
                        break
                    return s
                out=sorted(set(out)|(vset(a)&vset(bword)))
            except Exception: pass
        return out

    def my_translations(self, obj):
        """(14) 번역을 미리 잇지 않는다 — 두 언어 다 '확실히 겪은' 이름만 스스로 잇는다."""
        candidates = defaultdict(set)
        for row in self.grounded_object_evidence().get(obj, {}).values():
            candidates[row["lang"]].add(row["word"])
        # Legacy scalar API abstains on ambiguity; no frequency winner.
        out = {lang: next(iter(words)) for lang, words in candidates.items() if len(words) == 1}
        return out if len(out) >= 2 else {}

    def _j(self, w, with_batchim, without):
        """받침 있으면 앞엣것, 없으면 뒤엣것을 붙인다(간단 조사)."""
        try:
            code=ord(str(w)[-1])
            if 0xAC00<=code<=0xD7A3 and (code-0xAC00)%28: return f"{w}{with_batchim}"
            return f"{w}{without}"
        except Exception:
            return f"{w}{with_batchim}"

    def my_feeling(self, obj):
        """(47) 좋아/싫어는 규칙이 아니라 '겪을 때 기분'에서 나온다."""
        g=getattr(self,"grounding",{}) or {}
        e=g.get(obj) or {}
        n=e.get("기분n",0)
        if n<3: return "모름"
        mine=e.get("기분합",0.0)/n
        ts=sum(x.get("기분합",0.0) for x in g.values()); tn=sum(x.get("기분n",0) for x in g.values())
        base=(ts/tn) if tn else 0.0
        if mine>base+0.08: return "좋아"
        if mine<base-0.08: return "별로"
        return "그냥"

    def transfer_guess(self, word):
        """(37 심화) 전이: 같은 부류 형제가 가진 관계를 이 아이도 가질 거라 '추측'.
           확신 아님. 심화 포인트 — 형제 중 몇 명이 그 관계를 함께 가졌는지 세서
           '추측의 근거 강도'를 붙인다. 사람이 "이건 거의 확실"과 "그냥 한번 넘겨짚음"을
           구분하듯. 형제 4명 중 3명이 다리를 가지면 강한 추측, 1명만이면 약한 추측."""
        isa = getattr(self, "isa", {}); k = isa.get(word)
        if not k:
            return []
        web = getattr(self, "concept_web", {}) or {}
        # 같은 분류의 형제들(나 자신 제외)
        sibs = [s for s, kk in isa.items() if kk == k and s != word]
        if not sibs:
            return []
        mine = set(self._web_pairs(word))
        # (관계종류, 대상) 별로 그걸 가진 형제 수를 센다
        share = {}   # (kind,tgt) -> 형제 이름 목록
        for sib in sibs:
            for kind, tgt in self._web_pairs(sib):
                if (kind, tgt) in mine:
                    continue   # 이미 내가 아는 건 추측할 필요 없음
                share.setdefault((kind, tgt), []).append(sib)
        total = len(sibs)
        out = []
        # 많은 형제가 공유하는 관계일수록 앞에(강한 추측부터)
        for (kind, tgt), owners in sorted(share.items(), key=lambda x: -len(x[1])):
            cnt = len(owners)
            ratio = cnt / total
            if ratio >= 0.6:
                strength = "거의 그럴 거야"
            elif ratio >= 0.3:
                strength = "그럴 수도"
            else:
                strength = "혹시"
            rel = f"{tgt}{'의 일부' if kind == '부분-전체' else '와(과) 관계'}"
            eg = owners[0]
            out.append({
                "추측": f"{word}도 {rel}일지도",
                "확신": strength,
                "근거": f"{k} 형제 {total}개 중 {cnt}개가 그래 (예: {eg})",
                "비율": round(ratio, 2),
            })
            if len(out) >= 3:
                break
        return out

    def guess_partner_mind(self, word=None):
        """(43 심화) 상대의 '마음 상태'를 추측한다(확신 아님).
           지금까지는 partner_said로 '몇 번 물었나'만 셌다(단순 카운트).
           심화 — 그 빈도에서 상대의 상태를 미루어 짐작한다:
             · 내가 아는 건데 상대가 자꾸 물으면 → "상대는 이걸 아직 모르나 봐"
             · 상대가 자주 꺼내는 말 → "상대가 이걸 궁금해하는(관심 있는) 것 같아"
           내 마음이 아니라 '상대'를 추측하는 것. 그래서 다 '~인 듯/봐'로 말한다."""
        said = getattr(self, "partner_said", {}) or {}
        if not said:
            return []
        words = [word] if word else list(said.keys())
        out = []
        for w in words:
            n = said.get(w, 0)
            if n <= 0:
                continue
            i_know = self._already_know(w)
            if n >= 3 and i_know:
                guess = f"'{w}'을(를) 자꾸 묻는 걸 보니 상대는 아직 이걸 잘 모르나 봐"
                mind = "상대: 모름(추측)"
            elif n >= 3 and not i_know:
                guess = f"'{w}'을(를) 자주 꺼내는 걸 보니 상대가 이걸 궁금해하는 것 같아"
                mind = "상대: 관심(추측)"
            elif n == 2:
                guess = f"'{w}'을(를) 또 물어봤네 — 이게 상대한테 중요한가 봐"
                mind = "상대: 신경 씀(추측)"
            else:
                continue   # 한 번뿐이면 아직 판단 보류(넘겨짚지 않음)
            out.append({"말": w, "추측": guess, "상대마음": mind, "물은횟수": n})
        # 자주 물은 것부터
        out.sort(key=lambda x: -x["물은횟수"])
        return out

    def empathize(self, obj, partner_feeling=None):
        """(44 심화) 공감 — 상대가 어떤 것에 대해 감정을 말하면,
           내가 그걸 겪은 기분(my_feeling)에 비추어 상대 마음을 함께 느껴본다.
           로드맵 원칙: '감정이라고 배운 것'에 한해서만, 겪은 기분에서 나온다.
           내가 안 겪어본 것엔 지어내지 않고 정직하게 '나는 그건 잘 몰라'.
           partner_feeling: 상대가 밝힌 감정('좋아'/'싫어' 등, 없으면 추측만)."""
        mine = self.my_feeling(obj)   # "좋아"/"별로"/"그냥"/"모름"
        # 내가 그걸 겪어본 적이 있나(감각경험 장부)
        g = (getattr(self, "grounding", {}) or {}).get(obj) or {}
        felt_n = g.get("기분n", 0)
        if felt_n < 3 or mine == "모름":
            # 안 겪어봤으면 공감 흉내 내지 않고 정직히
            return {
                "대상": obj, "공감": False,
                "말": f"나는 {obj}을(를) 겪어본 적이 별로 없어서, 그 기분은 잘 몰라.",
                "내기분": mine,
            }
        # 상대가 밝힌 감정이 있으면 내 기분과 견줘본다
        if partner_feeling:
            same = (partner_feeling in ("좋아", "좋음") and mine == "좋아") or \
                   (partner_feeling in ("싫어", "별로", "싫음") and mine == "별로")
            if same:
                msg = f"나도 {obj} 그래 — 겪어보니 나도 {mine}였거든. 그 기분 알아."
            elif mine == "그냥":
                msg = f"너는 {obj}에 대해 {partner_feeling}구나. 나는 그냥 그랬는데, 사람마다 다른가 봐."
            else:
                msg = f"너는 {partner_feeling}구나. 나는 {obj} 겪을 땐 {mine}였어 — 우린 좀 다르네."
        else:
            # 상대 감정 모르면 내 경험을 근거로 조심스레
            if mine == "좋아":
                msg = f"{obj} 얘기구나. 나는 그거 겪을 때 기분이 좋았어 — 너도 그랬을까?"
            elif mine == "별로":
                msg = f"{obj} 얘기구나. 나는 그거 좀 별로였는데 — 너는 어땠어?"
            else:
                msg = f"{obj}은(는) 나한텐 그냥 그랬어. 너는 어떤 기분이야?"
        return {"대상": obj, "공감": True, "말": msg,
                "내기분": mine, "상대기분": partner_feeling, "겪은횟수": felt_n}

    def make_plan(self, n=3):
        """(39·41) 계획: 무엇을 어떤 순서로 알아볼지 스스로 정한다.
           궁금 목록 재포장이 아니라, 세 갈래의 '할 일'을 모아 우선순위로 세운다:
             (a) 모르는 것 찾아보기   — 자주 마주친 순(궁금 횟수)
             (b) 의심 해소하기        — 모순이 걸린 것(먼저 풀어야 다른 게 안 흔들림)
             (c) 얕게 아는 것 더 파기 — 이름만 알고 갈래가 적은 것
           각 할 일에는 '다음 행동'(검색/되짚기/더 겪기)을 붙인다.
           순서는 종류 가중치 × 절박함으로 정한다. 궁금함의 방향이 곧 계획이 됨."""
        tasks = []

        # (b) 의심 해소 — 가장 급함(모순을 안 풀면 믿는 게 계속 흔들림)
        doubts = getattr(self, "doubts", {}) or {}
        for w, cand in list(doubts.items()):
            n_cand = len(cand) if hasattr(cand, "__len__") else 1
            tasks.append({
                "할일": f"'{w}' 의심 풀기",
                "이유": f"모순({n_cand}개 후보)이 걸려 있어 먼저 확인해야 함",
                "다음행동": "search",   # 재조사해서 어느 쪽이 맞는지 증거 모으기
                "대상": w,
                "종류": "의심",
                "점수": 3.0 + 0.2 * n_cand,
            })

        # (a) 모르는 것 찾아보기 — 자주 마주친 순
        for w, cnt in self.what_im_curious(top=n + 5):
            tasks.append({
                "할일": f"'{w}' 알아보기",
                "이유": f"{cnt}번 마주쳤는데 아직 모름",
                "다음행동": "search",
                "대상": w,
                "종류": "궁금",
                "점수": 2.0 + 0.1 * cnt,
            })

        # (c) 얕게 아는 것 더 파기 — 이름만 알고 갈래가 적은 것
        try:
            isa = getattr(self, "isa", {}) or {}
            for w in list(isa.keys())[:40]:
                try:
                    depth = self.understand(w).get("이해깊이", 0)
                except Exception:
                    depth = 0
                if 0 < depth <= 2:   # 조금 알지만 얕음 → 더 팔 가치
                    tasks.append({
                        "할일": f"'{w}' 더 깊이 알기",
                        "이유": f"이름 정도만 앎(깊이 {depth}) — 모습·하는일·관계를 더 겪기",
                        "다음행동": "experience",   # 더 겪어서 갈래 채우기
                        "대상": w,
                        "종류": "얕음",
                        "점수": 1.0 + (2 - depth) * 0.3,
                    })
        except Exception:
            pass

        # 우선순위로 정렬(점수 높은 순), 같은 대상 중복은 첫 것만
        tasks.sort(key=lambda t: -t["점수"])
        seen, plan = set(), []
        for t in tasks:
            if t["대상"] in seen:
                continue
            seen.add(t["대상"])
            plan.append(t)
            if len(plan) >= n:
                break
        return plan

    def self_assess(self):
        """(40·48) 자기평가: 뭘 확실히 알고, 뭘 배우는 중이고, 뭘 모르는지 스스로 본다."""
        known=self._count_known()
        abstracts=[]
        try:
            for wd in list(getattr(self,"isa",{}).keys())[:30]:
                if self.concept_of(wd).get("추상") is True: abstracts.append(wd)
        except Exception: pass
        return {"확실": 0, "감각근거_후보": known,
                "배우는중": max(0,len(self.word_link)-known),
                "궁금": len(getattr(self,"curiosity",{}) or {}),
                "의심": len(getattr(self,"doubts",{}) or {}),
                "관계": sum(len(v) for v in (getattr(self,"concept_web",{}) or {}).values()),
                "비유": len(getattr(self,"metaphors",{}) or {}),
                "추상으로_아는것": abstracts[:8]}

    def _learn_from_statement(self, text):
        """(35·45) 사람이 '문장'으로 말하면 → 배우고, 내가 아는 것과 어긋나면
           그대로 믿지 않고 되묻는다. 어긋나도 같이 쓰는 말이 겹치면 비유로 알아듣는다."""
        t=text.strip()
        first=t.split()[0]
        for p in ("은","는","이","가"):
            if first.endswith(p) and len(first)>1:
                first=first[:-1]; break
        old=getattr(self,"isa",{}).get(first)
        m0=set((getattr(self,"metaphors",{}) or {}).keys())
        bnew=self.learn_isa(first, t)
        try: self.learn_relation(first, t)
        except Exception: pass
        try: self.learn_cause(first, t)
        except Exception: pass
        m1=getattr(self,"metaphors",{}) or {}
        if first in m1 and first not in m0:
            mm=m1[first]
            return {"say": f"아, 그건 비유구나 — 사람들이 {self._j(first,'을','를')} {mm.get('처럼')}처럼 말하네({', '.join(mm.get('같이쓰는말',[])[:2])} 같이 써서).",
                    "mind": "(34) 분류는 어긋나지만 같이 쓰는 말이 겹침 → 비유로 이해"}
        if old and bnew and old!=bnew and first in getattr(self,"doubts",{}):
            return {"say": f"어? 나는 {self._j(first,'이','가')} {self._j(old,'이라고','라고')} 알아. 농담이야, 아니면 내가 틀린 거야?",
                    "mind": "(45) 들은 말이 아는 것과 어긋남 — 그대로 안 믿고 되물음(의심에 기록)"}
        if bnew and bnew!=first:
            return {"say": f"오, {self._j(first,'이','가')} {self._j(bnew,'이구나','구나')}. 기억할게.",
                    "mind": "(35) 사람이 말한 문장에서 배움 — 말한 걸 추론 재료로"}
        return None

    def learn_isa(self, word, summary):
        """설명에서 분류를 배운다. 단, 기존과 다른 분류가 오면 덮어쓰지 않고
           '모순'으로 표시해 의심한다(아무거나 안 믿기)."""
        if not hasattr(self, "isa"):
            self.isa = {}     # word -> 상위 분류(믿는 것)
        if not hasattr(self, "doubts"):
            self.doubts = {}  # word -> [충돌하는 분류들] (의심 중)
        b = self._extract_isa(word, summary)
        if not b or b == word:
            return b
        old = self.isa.get(word)
        if old is None:
            self.isa[word] = b          # 처음 배움 — 믿는다
        elif old != b and not self._same_branch(old, b):
            # (34) 분류는 어긋나는데 '같이 쓰는 말'이 겹치면 — 비유로 알아듣는다.
            #  예) "시간은 돈이다": 시간≠돈이지만 둘 다 '쓰다·아끼다'와 같이 쓰임 → 비유.
            _shared = self._shared_verbs(word, b)
            if len(_shared) >= 2:
                if not isinstance(getattr(self, "metaphors", None), dict): self.metaphors={}
                self.metaphors[word] = {"처럼": b, "같이쓰는말": _shared[:4]}
            else:
                # 겹치지도 않으면 진짜 모순 → 의심한다
                self.doubts.setdefault(word, [])
                for x in (old, b):
                    if x not in self.doubts[word]:
                        self.doubts[word].append(x)
        # 같은 갈래면(파충류 vs 척추동물) 더 구체적인 걸 유지
        return b

    def _same_branch(self, a, b):
        """a와 b가 같은 분류 갈래인가(한쪽이 다른쪽의 상위/하위)."""
        isa = getattr(self, "isa", {})
        # a 위로 올라가며 b 만나나
        cur = a; seen = set()
        while cur and cur not in seen:
            seen.add(cur)
            if cur == b: return True
            cur = isa.get(cur)
        cur = b; seen = set()
        while cur and cur not in seen:
            seen.add(cur)
            if cur == a: return True
            cur = isa.get(cur)
        return False

    def detect_contradictions(self):
        """배운 것끼리 안 맞는 것(모순)을 찾는다. 의심 목록을 돌려준다."""
        out = []
        for word, conflicting in getattr(self, "doubts", {}).items():
            if len(conflicting) >= 2:
                out.append({"about": word, "conflict": conflicting,
                            "note": f"'{word}'이(가) {' / '.join(conflicting)} 중 무엇인지 안 맞음"})
        return out

    def what_to_recheck(self):
        """모순 때문에 다시 확인해야 할 것들 → 호기심에 올려 재조사하게."""
        rechecks = []
        for c in self.detect_contradictions():
            self._wonder(c["about"])   # 다시 궁금해함(확인하려고)
            rechecks.append(c["about"])
        return rechecks

    def make_hypothesis(self, word):
        """가설 세우기: 모순난 후보 중 어느 게 더 그럴듯한지 추측한다.
           근거 — 그 후보가 자기가 아는 다른 것들과 얼마나 일관되나(연결).
           반환: {가설, 후보별 점수, 근거}."""
        candidates = getattr(self, "doubts", {}).get(word)
        if not candidates:
            return None
        rel = getattr(self, "relations", {})
        isa = getattr(self, "isa", {})
        # word와 연결된(관련된) 것들
        neighbors = set(rel.get(word, []))
        # 이웃들이 어떤 분류에 속하는지 — 가장 많은 분류가 그럴듯
        score = {c: 0 for c in candidates}
        reasons = {c: [] for c in candidates}
        for nb in neighbors:
            nb_class = isa.get(nb)
            for c in candidates:
                # 이웃의 분류가 후보와 같거나, 이웃 자체가 후보면 점수
                if nb_class == c or nb == c:
                    score[c] += 2
                    reasons[c].append(f"{nb}이(가) {c}와 통함")
                # 후보가 이웃의 상위 분류면 점수
                cur = isa.get(nb); hops = 0
                while cur and hops < 3:
                    if cur == c:
                        score[c] += 1
                        reasons[c].append(f"{nb}→…→{c}")
                        break
                    cur = isa.get(cur); hops += 1
        best = max(score, key=score.get)
        if score[best] == 0:
            # 근거 없으면 가설 못 세움(그냥 더 찾아봐야)
            return {"word": word, "hypothesis": None, "scores": score,
                    "note": "어느 쪽이 맞을지 근거가 부족 — 더 조사 필요"}
        return {"word": word, "hypothesis": best, "scores": score,
                "because": reasons[best][:3],
                "note": f"아마 '{word}'은(는) '{best}'일 것 같다"}

    def verify_hypothesis(self, word):
        """가설을 검증한다: 가설을 세우고, 재조사 결과가 지지하면 채택해 모순 해소.
           ※ 진짜 검증은 재조사(크롤링)가 필요 — 네 컴퓨터. 여기선 아는 것으로 판단."""
        h = self.make_hypothesis(word)
        if not h or not h.get("hypothesis"):
            return {"word": word, "resolved": False,
                    "note": (h or {}).get("note", "가설 못 세움")}
        best = h["hypothesis"]
        # 가설 채택: 모순 해소 — 믿는 분류를 가설로 정하고 의심에서 내림
        self.isa[word] = best
        if hasattr(self, "doubts") and word in self.doubts:
            self.doubts.pop(word, None)
        return {"word": word, "resolved": True, "conclusion": best,
                "because": h.get("because", []),
                "note": f"검증 결과 '{word}'은(는) '{best}'로 결론(모순 해소)"}

    def learn_cause(self, word, summary):
        """설명 문장에서 인과(원인→결과)를 배운다. 'A 때문에 B', 'A면 B'.
           추론 3단계 — '왜?'에 답하기 위한 재료. (분류보다 어려워 신뢰도 낮음)"""
        if not summary:
            return []
        if not hasattr(self, "causes"):
            self.causes = {}   # 결과 -> [(원인, 방식), ...]
        import re
        found = []
        s = summary.strip()
        m = re.search(r'(\S+(?:\s+\S+)?)\s*때문에\s*(.+?)[.다]?$', s)
        if m:
            found.append((m.group(1).strip(), m.group(2).strip().rstrip('.'), "때문에"))
        m = re.search(r'(.+?)(?:으면|면)\s+(.+?)[.]?$', s)
        if m and not found:
            found.append((m.group(1).strip(), m.group(2).strip().rstrip('.'), "~면"))
        for cause, effect, how in found:
            self.causes.setdefault(effect, [])
            if (cause, how) not in self.causes[effect]:
                self.causes[effect].append((cause, how))
            # word 자체도 결과 키로 (공룡 멸종 → 공룡으로도 찾게)
            self.causes.setdefault(word, [])
            if (cause, how) not in self.causes[word]:
                self.causes[word].append((cause, how))
        return found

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

    def infer_isa(self, start, max_depth=5):
        """추론 2단계: 분류(IS-A)만 타고 정확히 추론한다.
           공룡→파충류→척추동물→동물 이면 '공룡은 동물이다'.
           1단계(관련의 관련)와 달리 '~은 ~이다'만 타므로 더 정확."""
        isa = getattr(self, "isa", {})
        chain = []
        cur = start
        seen = {start}
        for _ in range(max_depth):
            up = isa.get(cur)
            if not up or up in seen:
                break
            seen.add(up)
            chain.append(up)
            cur = up
        # start는 chain의 모든 상위 분류'이다'
        return [{"is_a": c, "because": f"{start}" + "".join(f"→{x}" for x in chain[:chain.index(c)+1])}
                for c in chain]

    def what_i_inferred(self, start, top=8):
        """추론 결과: 분류 기반(정확) 우선, 그 다음 관련 기반(추측)."""
        out = []
        for r in self.infer_isa(start):
            out.append({"guess": r["is_a"], "kind": "분류(~이다)", "because": r["because"]})
        for thing, path in self.infer(start):
            if thing not in [o["guess"] for o in out]:
                out.append({"guess": thing, "kind": "관련(추측)", "because": " → ".join(path)})
            if len(out) >= top:
                break
        return out[:top]

    def say_thought(self, start, lang="ko"):
        """통합: 추론한 것을 '말로' 표현한다 (생각 → 언어).
           추론(분류 사슬)을 'A는 B이다' 문장으로 만든다.
           지금까진 추론 결과가 데이터로만 있었는데, 이제 입 밖으로 낸다."""
        thoughts = self.infer_isa(start)
        if not thoughts:
            return []
        said = []
        for r in thoughts:
            b = r["is_a"]
            if lang == "ko":
                # 'A는 B이다' — 받침 규칙으로 은/는, 이다/다
                try:
                    import josa
                    topic = josa.attach(start, "topic")     # 공룡은
                except Exception:
                    topic = start
                # B가 받침 있으면 '이다', 없으면 '다'
                ida = "이다" if josa.has_batchim(b) else "다"
                sentence = f"{topic} {b}{ida}"
            else:
                sentence = f"{start} is a {b}"   # 영어 기본
            said.append({"sentence": sentence, "because": r["because"]})
        return said

    def _search_and_learn(self, thing):
        """모르는 것 하나를 크롤링·번역으로 찾아 환경에 새 사물로 추가하고 학습.
           크롤링(설명·연결단어·사진) + 번역. 못 찾으면 None."""
        result = {"learned_as": thing, "langs": {}, "summary": None, "links": [], "image": None, "error": None, "source": None}
        got = False
        # 1) 크롤링/검색: 진짜는 네 컴퓨터.
        try:
            if SETTINGS.get('real_search'):
                # 사람처럼 브라우저로 검색엔진에서 검색 → 여러 사이트 조사
                import browser_search
                res = browser_search.research(thing, max_sites=20)
                if res and (res.get("summary") or res.get("links")):
                    result["summary"] = res.get("summary")
                    result["links"] = res.get("links", [])
                    result["image"] = (res.get("images") or [None])[0]
                    # 출처: 어느 사이트에서 가져왔나
                    sites = res.get("sites") or []
                    if sites:
                        urls = [s.get("url") for s in sites if s.get("url")]
                        result["source"] = "🌐 인터넷 검색 — " + ", ".join(urls[:2]) if urls else "🌐 인터넷 검색"
                    else:
                        result["source"] = "🌐 인터넷 검색"
                    got = True
                else:
                    result["error"] = "검색은 됐지만 내용을 못 가져왔어요(결과 없음/구조 다름)."
            elif SETTINGS.get('real_translation') or SETTINGS.get('real_image'):
                import crawler
                page = crawler.crawl(thing, "ko")
                if page and (page.get("summary") or page.get("links")):
                    result["summary"] = page.get("summary")
                    result["links"] = page.get("links", [])
                    result["image"] = page.get("image")
                    result["source"] = f"🌐 위키백과 (ko.wikipedia.org/wiki/{thing})"
                    got = True
        except Exception as e:
            # 에러를 삼키지 않고 남긴다 — 왜 안 되는지 알 수 있게(playwright 없음 등)
            result["error"] = f"{type(e).__name__}: {e}"
        # 검증용: 막힌 환경이면 샘플 페이지로 꼬리물기 구조 확인
        if not got and thing in _SAMPLE_PAGES:
            p = _SAMPLE_PAGES[thing]
            result["summary"] = p.get("summary")
            result["links"] = p.get("links", [])
            result["source"] = "📦 샘플(내장 — 인터넷 아님)"
            got = True
        # 2) 번역(kaikki/샘플)
        tr = None
        try:
            if SETTINGS.get('real_translation'):
                import translate_loader
                tr = translate_loader.fetch_translations_real(thing, want_langs=None)
        except Exception:
            tr = None
        if not tr:
            tr = _SAMPLE_TRANSLATIONS.get(thing)
        if tr:
            result["langs"] = dict(tr)
            got = True
        if not got:
            # 못 배웠어도 에러가 있으면 그건 돌려준다(왜 안 됐는지 화면에 보이게)
            return result if result.get("error") else None
        # 검색 결과는 간접 정보다. 직접 경험으로 반복 학습한 것처럼
        # word_link를 증가시키지 않는다. 사전/환경 후보만 등록한다.
        obj = thing
        self.world.add_object(obj, thing, "ko")
        for code, w in result["langs"].items():
            self.world.add_object(obj, w, code)
            self.world.enable_lang(code)
        # 검색·번역·내장 샘플의 출처를 별도로 보존한다.
        if not hasattr(self, "indirect_knowledge"):
            self.indirect_knowledge = {}
        self.indirect_knowledge[thing] = {
            "source": result.get("source") or ("translation" if result["langs"] else "unknown"),
            "summary": result.get("summary"),
            "langs": dict(result["langs"]),
            "links": list(result["links"]),
        }
        if obj not in self.world.nouns:
            self.world.nouns.append(obj)
        return result

    def live(self, steps, injected=None):
        with self.lock:
            evs=[]
            durable = bool(getattr(self, "_ledger_identity", None))
            for n in range(steps):
                try:
                    evs.append(self.live_one(injected if n==0 else None))
                    if durable:
                        # Commit each completed experience, not only the batch.
                        self._save_general_durable()
                except BaseException:
                    if durable:
                        self._durable_failed = True
                    raise
            self.save()
            return evs

    def stats(self):
        rate=(self.hits/self.chances*100) if self.chances else None
        avg_mood=(self.mood_sum/self.lived) if self.lived else None
        days=self.lived; years=days/TICKS_PER_YEAR
        st=stage_for_learning(self)   # 나이가 아니라 학습으로 단계 판정
        avg_reward=(self.reward_sum/self.reward_n*100) if self.reward_n else None
        recent=(sum(self.recent_reward)/len(self.recent_reward)*100) if self.recent_reward else None
        return {
            "lived":self.lived,"rate":rate,"patterns":len(self.memory),
            "mem_len":self.mem_len,"saved":os.path.exists(MEMORY_FILE),
            "mood":round(self.mood,3),
            "avg_mood":round(avg_mood,3) if avg_mood is not None else None,
            "feeling":self.last_feeling,
            "age_days":days,"age_years":round(years,2),
            "age_label":f"{int(years)}살 {int(days % TICKS_PER_YEAR)}일",
            "stage_id":st["id"],"stage_name":st["name"],"stage_built":st.get("built",True),
            # 2단계: 진짜 학습 지표
            "skill_lifetime":round(avg_reward,1) if avg_reward is not None else None,
            "skill_recent":round(recent,1) if recent is not None else None,
            "situations_learned":len(self.q),
            "words_known":(self._known_word_count() if SETTINGS.get("world") == "computer" else self.words_known),
            "sentences_heard":self.sentences_heard,
            "syntax_pairs":sum(len(words) for lang in self.syntax.values() for words in [lang] for t in words),
            "growth_curve":self.growth_curve[-120:],
            "development_policy":"experience_coverage",
            "legacy_reward_active":self.world.legacy_reward_enabled,
        }

    # ── 자동 저장 대상: 단순 dict 학습 상태들 ──
    # 새 능력을 만들면 여기에 이름만 추가하면 save/load가 자동 처리.
    # (손으로 나열하다 자꾸 빼먹던 문제를 근본 해결)
    _SIMPLE_STATE = [
        "sensory_contexts", "reported_sensory_contexts", "sensory_word_experiences", "media_reference_keys", "action_effects", "word_current", "word_history", "curiosity",
        "relations", "isa", "causes", "doubts", "concept_web",
        "grounding", "metaphors", "talk_topics", "partner_said", "first_words",
        "goal_log", "indirect_knowledge", "language_state", "open_questions", "open_problems", "solved_problems", "method_state", "concept_state", "hypothesis_state", "imitation_state", "recall_state", "sleep_state", "surprise_state", "lp_state", "frame_shapes", "emotion_state", "step_state", "social_state", "practice_state", "map_state", "milestone_state", "plan_state", "chunk_state", "help_state", "mind_state", "know_state", "speech_state", "people_state", "run_state", "ask_help_state", "pending_utterance", "computer_log_total", "read_pages", "heard_answers", "current_goal", "goal_history", "computer_log", "computer_env_state", "teaching_events", "unlabeled_observations", "pending_sensory_forecast", "pending_attention_forecasts", "pending_cross_forecast", "passive_prediction", "labeled_observations", "observed_event_ids", "observed_event_fingerprints", "label_corrections", "reobservation_requests",
    ]

    def _memory_snapshot(self, checkpoint=None):
        def sig2s(t): return "~".join(t)        # 가변 길이 신호 → 문자열
        mem={}
        for key,nx in list(self.memory.items()):
            ks="|".join(sig2s(t) for t in key)
            mem[ks]={sig2s(t):c for t,c in list(nx.items())}
        q={}; qn={}
        for sig,av in list(self.q.items()):
            sk=sig2s(sig)
            q[sk]={k:v for k,v in av.items()} if isinstance(av,dict) else {a:0.0 for a in ACTIONS}
            _nv=self.qn.get(sig)
            # 항상 모든 행동을 담아 저장한다(빈 dict/일부만 저장 금지 → 불러올 때 KeyError 방지)
            qn[sk]={a:int((_nv or {}).get(a,0)) for a in ACTIONS}
        data={"mem_len":self.mem_len,"hits":self.hits,"chances":self.chances,
              "lived":self.lived,"mood":self.mood,"mood_sum":self.mood_sum,
              "reward_sum":self.reward_sum,"reward_n":self.reward_n,
              "hist_tail":self.hist[-self.mem_len:] if self.hist else [],
              "explored":sorted(self.explored),
              "working_memory":list(self.working_memory),
              "episodes":list(self.episodes),
              "world_state":self._world_snapshot(),
              "memory":mem,"q":q,"qn":qn,
              "last_signal":list(self.last_signal) if self.last_signal is not None else None,
              "growth_curve":self.growth_curve,
              "last_action":self.last_action, "trace":list(self.trace),
              "recent_reward":list(self.recent_reward),
              "reward_bin_sum":self._bin_sum, "reward_bin_n":self._bin_n,
              "word_link":{o:{l:dict(w) for l,w in langs.items()} for o,langs in list(self.word_link.items())},
              "obj_attr":{o:dict(a) for o,a in list(self.obj_attr.items())},
              "syntax":{lg:{t:dict(n) for t,n in words.items()} for lg,words in list(self.syntax.items())},
              "sentence_experiences": self.sentence_experiences,
              "pair_experiences": self.pair_experiences,
              "syntax3":{lg:{",".join(roles):cnt for roles,cnt in d.items()} for lg,d in list(self.syntax3.items())},
              "role_words":{lg:{r:dict(w) for r,w in roles.items()} for lg,roles in list(self.role_words.items())},
              "sentences_heard":self.sentences_heard}
        # Keep ledger path as an explicit setting, never overwrite external DB on save.
        data["event_ledger_path"] = self._event_ledger_path
        data["ledger_identity"] = getattr(self, "_ledger_identity", None)
        (data["event_ledger_checkpoint_count"],
         data["event_ledger_checkpoint_digest"]) = (self._ledger_checkpoint_snapshot() if checkpoint is None else checkpoint)
        # 자동 저장: 등록된 단순 상태들(빼먹지 않게)
        env = getattr(self, "_env", None)
        if env is not None:
            self.computer_env_state = {"kind": getattr(env.source, "kind", None), "state": env.snapshot()}
        ml_ = getattr(self, "_mlearner", None)
        if ml_ is not None:
            self.method_state = ml_.snapshot()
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
        return {
            "i": w.i, "dir": w.dir,
            "attention":w.attention, "contact":w.contact,
            "noise":w.noise, "focus_object":w.focus_object,
            "objects": w.objects, "obj_attr": w.obj_attr,
            "active_langs": list(w.active_langs),
            "vision_cache": {k: v for k, v in w.vision_cache.items() if v != "_pending"},
            "sightings": w.sightings,
            "vision_cache_sources":w.vision_cache_sources,
            "audio_cache_sources":w.audio_cache_sources,
            "audio_cache": w.audio_cache,
            "last_object": w.last_object, "last_lang": w.last_lang,
            "last_word": w.last_word, "last_attr": w.last_attr,
            "last_vision_source": w.last_vision_source, "last_audio_source": w.last_audio_source,
            "pending": w.pending,
        }

    def _restore_world(self, state):
        if not isinstance(state, dict):
            return
        w = self.world
        for key in ("objects", "obj_attr", "vision_cache", "sightings", "audio_cache", "vision_cache_sources", "audio_cache_sources"):
            value = state.get(key)
            if isinstance(value, dict):
                getattr(w, key).update(value)
        for key in ("i", "dir", "attention", "contact", "noise", "focus_object",
                    "last_object", "last_lang", "last_word", "last_attr",
                    "last_vision_source", "last_audio_source"):
            if key in state:
                setattr(w, key, state[key])
        if isinstance(state.get("active_langs"), list):
            w.active_langs = list(state["active_langs"])
        if isinstance(state.get("pending"), list):
            w.pending = state["pending"]

    def _warn_unsaved(self, data):
        """저장 안 된 학습 상태가 있으면 알려준다(까먹음 방지 안전장치)."""
        known = set(data.keys()) | {
            "memory","q","qn","trace","recent_reward","world","rng",
            "working_memory","explored","hist","last_signal","growth_curve","episodes",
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
        self.reward_sum=d.get("reward_sum",0.0); self.reward_n=d.get("reward_n",0)
        self.hist=[tuple(x) for x in d.get("hist_tail",[])]
        self.explored=set(d.get("explored",[]))
        self._close_long_memory()
        self._legacy_episodes = list(d.get("episodes", []))   # 옛 기억(장부 없던 때) 옮기기용
        self.episodes=deque(self._legacy_episodes[-RECENT_EPISODES:], maxlen=RECENT_EPISODES)
        self._restore_world(d.get("world_state", {}))
        if isinstance(d.get("working_memory"), list):
            self.working_memory.clear()
            self.working_memory.extend(d["working_memory"])
        ls=d.get("last_signal"); self.last_signal=tuple(ls) if ls is not None else None
        self.growth_curve=d.get("growth_curve",[])
        self.last_action=d.get("last_action")
        self.trace.clear()
        self.trace.extend((tuple(sig), action) for sig, action in d.get("trace", []))
        self.recent_reward.clear()
        self.recent_reward.extend(d.get("recent_reward", []))
        self._bin_sum=d.get("reward_bin_sum", 0.0)
        self._bin_n=d.get("reward_bin_n", 0)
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
        self.q=defaultdict(lambda:{a:0.0 for a in ACTIONS})
        self.qn=defaultdict(lambda:{a:0 for a in ACTIONS})
        for sk,av in d.get("q",{}).items():
            if isinstance(av,dict):   # 모든 행동이 다 있는 틀에 덮어씌운다(키 빠짐 방지)
                base={a:0.0 for a in ACTIONS}
                for k,v in av.items():
                    try: base[k]=float(v)
                    except Exception: pass
                self.q[s2sig(sk)]=base
        for sk,nv in d.get("qn",{}).items():
            if isinstance(nv,dict):   # 빈 dict나 일부만 저장된 옛 파일도 여기서 고쳐짐
                base={a:0 for a in ACTIONS}
                for k,v in nv.items():
                    try: base[k]=int(v)
                    except Exception: pass
                self.qn[s2sig(sk)]=base
        self.syntax=defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
        for lg,words in d.get("syntax",{}).items():
            for t,n in words.items():
                for w,c in n.items(): self.syntax[lg][t][w]=c
        self.sentences_heard=d.get("sentences_heard",0)
        if not hasattr(self,'role_words') or True:
            self.role_words=defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
            for lg, roles in d.get("role_words",{}).items():
                for r, w in roles.items():
                    for word, c in w.items():
                        self.role_words[lg][r][word]=c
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
        self._lang = None   # 말 배운 것은 language_state에서 다시 만든다
        self._mlearner = None   # 배운 방법·수수께끼는 method_state에서 다시 만든다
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
        self.sentence_experiences = d.get("sentence_experiences", {})
        self.pair_experiences = d.get("pair_experiences", [])
        # 세 단어 문법 학습 복원 (까먹지 않게)
        self.syntax3=defaultdict(lambda: defaultdict(int))
        for lg, dd in d.get("syntax3",{}).items():
            for roles_str, cnt in dd.items():
                self.syntax3[lg][tuple(roles_str.split(","))]=cnt
        self.role_words=defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
        for lg, roles in d.get("role_words",{}).items():
            for r, w in roles.items():
                for word, c in w.items():
                    self.role_words[lg][r][word]=c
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
        try:
            age=int(b.lived/TICKS_PER_YEAR); known=b._count_known()
        except Exception:
            age=0; known=0
        if SETTINGS.get('world') == 'computer':
            goal = (getattr(b, "current_goal", None) or {}).get("word")
            names = ", ".join(c[0] for c in curious_now[:3]) or "없음"
            return (f"💻 사는 중 — {b.lived}걸음, 읽은 페이지 {len(getattr(b, 'read_pages', {}))}개, "
                    f"궁금: {names}" + (f", 찾는 중: '{goal}'" if goal else ""))
        if not curious_now:
            return f"🍼 살아가는 중 — 나이 {age}살, 아는 단어 {known}개 (세상을 둘러보는 중 — 아직 확실히 모르는 걸 모으고 있어요)"
        names = ", ".join(c[0] for c in curious_now[:3])
        if not search_on:
            return f"❓ 궁금: {names} — 검색이 꺼져 있어요 (⚙설정)"
        return f"⏳ 궁금: {names} — 곧 찾아볼게요 (나이 {age}살, 아는 단어 {known}개)"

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
                    if SETTINGS.get('world') == 'computer':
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
                # ② 탐험/보고: 몇 덩어리마다. 에러는 절대 조용히 삼키지 않는다
                # 컴퓨터 세상에서는 살아가는 것 자체가 검색·읽기다(옛 브라우저 탐험은 안 함)
                if (self.curious_auto and self.loops % self.curious_every == 0
                        and SETTINGS.get('world') != 'computer'):
                    try:
                        with b.lock:
                            curious_now = b.what_im_curious(5) if hasattr(b,"what_im_curious") else []
                            search_on = SETTINGS.get('real_search')
                            learned=b.explore_curiosity(max_items=3, depth=2)
                            if learned:
                                for thing, info in learned:
                                    summ=(info.get("summary") or "")[:40]
                                    src2=info.get("source") or ""
                                    line=f"🔍 '{thing}' 찾아 배움" + (f" — {summ}" if summ else "")
                                    if src2: line += f"\n      └ 출처: {src2}"
                                    self._log(line)
                                    try:
                                        thoughts=b.say_thought(thing) if hasattr(b,"say_thought") else []
                                        for t in thoughts[:1]:
                                            self._log(f"💭 추론: {t['sentence']}")
                                    except Exception:
                                        pass
                            else:
                                self._log(self._status_line(b, curious_now, search_on))
                            try:
                                for c in b.detect_contradictions()[:1]:
                                    self._log(f"❓ 의심: {c['note']}")
                            except Exception:
                                pass
                            # (36) 처음 확실히 알게 된 말 — 말해본 걸 알려준다
                            try:
                                _fw=getattr(b,"first_words",[]) or []
                                if not hasattr(self,"_fw_seen"): self._fw_seen=0
                                for _it in _fw[self._fw_seen:][:3]:
                                    self._log(f"🗣 '{_it.get('단어')}' 확실히 알게 됨 — 처음 말해봄: {_it.get('말')}")
                                self._fw_seen=len(_fw)
                            except Exception: pass
                            # (39·40) 계획과 자기평가를 가끔 소리내어
                            if self.loops % (self.curious_every*4) == 0:
                                try:
                                    _pl=b.make_plan(3)
                                    if _pl: self._log("📋 계획: " + " → ".join(p["할일"] for p in _pl))
                                    _sa=b.self_assess()
                                    self._log(f"🪞 자기평가: 확실 {_sa['확실']} · 배우는중 {_sa['배우는중']} · 궁금 {_sa['궁금']} · 의심 {_sa['의심']} · 비유 {_sa['비유']}")
                                except Exception: pass
                            if self.loops % (self.curious_every*3) == 0:
                                goals=b.pursue_goals(depth=2)
                                for g in (goals.get("goals") or [])[:1]:
                                    self._log(f"🎯 스스로 목표: '{g['goal']}' ({g['why']})")
                            b.save()
                        self._beat=time.time()
                    except Exception as e:
                        self._log(f"💥 탐험 중 문제: {type(e).__name__}: {str(e)[:80]}")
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
        # 명사-동사 의미 짝(연어) 로드 — '물 마시다'처럼 어울리는 짝.
        try:
            import collocation_loader
            ko_verbs = b.world.verbs_by_lang.get('ko', [])[:120]
            ko_pairs = collocation_loader.load_pairs(ko_verbs, topn=5)
            b.world.colloc_by_lang['ko'] = ko_pairs
            b.world.collocations = ko_pairs   # 구 호환
        except Exception as e:
            print('한국어 연어 건너뜀(kollocate 없음?):', e)
        try:
            import collocation_loader_en
            # 영어는 동사 전체로(파일 작아 빠름)
            en_pairs = collocation_loader_en.load_pairs(topn=5, min_score=4.0)
            b.world.colloc_by_lang['en'] = en_pairs
            # 영어 주어 짝(nsubj): people eat 같은. 세 단어 주어용.
            if not hasattr(b.world, 'subj_pairs_by_lang'):
                b.world.subj_pairs_by_lang = {}
            b.world.subj_pairs_by_lang['en'] = collocation_loader_en.load_subjects(min_score=4.0)
            # 영어 주어 후보 전체(목록)
            allsub = set()
            for vs in b.world.subj_pairs_by_lang['en'].values():
                allsub.update(vs)
            b.world.subjects_by_lang['en'] = [s for s in allsub if s in b.world.nouns] or list(allsub)
        except Exception as e:
            print('영어 의미짝 건너뜀:', e)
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

if __name__=="__main__":
    b=Baby()
    # 진짜 학습 검증: 초반 vs 후반 행동 성공률(보상)
    early=[]; late=[]
    N=60000
    for t in range(N):
        ev=b.live_one()
        if ev["reward"] is not None and b.last_signal is not None:
            if t<N*0.1: early.append(ev["reward"])
            elif t>N*0.9: late.append(ev["reward"])
    s=b.stats()
    print(f"나이 {s['age_label']} / 단계 {s['stage_id']} {s['stage_name']}")
    e=sum(early)/len(early)*100; l=sum(late)/len(late)*100
    print(f"행동 성공률  초반 {e:.1f}%  →  후반 {l:.1f}%   (오르면 진짜 학습)")
    print(f"평생 {s['skill_lifetime']}%  /  최근 {s['skill_recent']}%  /  배운 상황 {s['situations_learned']}개")
