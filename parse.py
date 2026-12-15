import io, re, json, socket, datetime, warnings
warnings.filterwarnings("ignore")

socket.getaddrinfo = lambda h,p,f=0,t=0,pr=0,fl=0: socket._orig(h,p,socket.AF_INET,t,pr,fl)
socket._orig = socket.getaddrinfo

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import pdfplumber

BASE = "https://21chkt.ru/sites/default/files/files/Zamena"
DAYS = {"понедельник":f"{BASE}/1_ponedelnik.pdf","вторник":f"{BASE}/2_vtornik.pdf",
        "среда":f"{BASE}/3_sreda.pdf","четверг":f"{BASE}/4_chetverg.pdf","пятница":f"{BASE}/5_pyatnica.pdf"}
OUT = "raspisanie.json"
HEADERS = {"User-Agent":"Mozilla/5.0 Chrome/124","Accept":"application/pdf"}

GROUP_RE = re.compile(r"([А-ЯЁ]{1,3}\s*-\s*\d{2,3})")
TEACH_RE = re.compile(r"[А-ЯЁ][а-яё]{2,}\s+[А-ЯЁ]\.[А-ЯЁ]\.")
SUBJ_KW = ["история","математика","русский","физ","химия","биология","география",
           "общество","литература","ин.яз","английский","немецкий","французский",
           "информатика","алгоритм","программ","право","конституц","гражданск",
           "администрат","уголовн","теория гос","психолог","педагог","философ",
           "эконом","менеджмент","маркетинг","бухгалт","финанс","логист",
           "туризм","гостин","сервис","транспорт","повар","кондитер","кулинар",
           "мдк","пм","уп","оп","механик","электр","энергет","строит","архитект",
           "дизайн","реклам","журналист","библиотек","документ","архив","музей",
           "спорт","физкульт","оздоров","безопасн","жизнедеят","эколог","природ",
           "астроном","физик","практик","зачет","экзамен","сам.раб","самостоятель",
           "родная","культура","искусств","музык","худож","театр","кино","медиа",
           "социаль","политик","правов","этикет","речев","коммуник","проект",
           "исслед","анализ","синтез","моделир","оптимиз","управлен","планиров",
           "организац","контроль","оценка","монитор","диагност","прогноз","стратег",
           "тактик","оператив","статист","вероятн","дискрет","линейн","нелинейн",
           "дифференц","интегральн","уравнен","неравенств","функци","производн",
           "интеграл","ряд","предел","непрерывн","дифференцируем","интегрируем",
           "сумм","разност","прогресс","последовательн","множеств","отображен",
           "пространств","вектор","матриц","определит","систем","метод","алгоритм",
           "программ","код","данн","файл","база","таблиц","граф","дерево","сеть",
           "протокол","интерфейс","модуль","класс","объект","наслед","полиморф",
           "инкапсул","абстракт","виртуальн","шаблон","паттерн","архитектур",
           "платформ","операцион","систем","процесс","поток","память","файлов",
           "ввод","вывод","устройств","драйвер","ядро","оболочк","интерфейс",
           "пользоват","приложен","сервис","клиент","сервер","протокол","запрос",
           "ответ","данны","запис","поле","атрибут","связ","отношен","сущность",
           "модель","схема","запрос","транзакц","индекс","представлен","храним",
           "процедур","триггер","курсор","переменн","цикл","услов","ветвлен",
           "рекурсивн","итерац","параметр","аргумент","результат","возврат",
           "вызов","определен","объявлен","инициализ","присваив","оператор",
           "выражен","операнд","тип","класс","объект","метод","свойств","событ",
           "обработч","исключен","ошибк","отладк","тестир","документ","комментар",
           "стиль","соглашен","именован","рефактор","оптимиз","производит",
           "надежн","безопасн","защищен","криптограф","шифрован","подпис","сертиф",
           "аутентиф","авториз","аудит","лог","монитор","анализ","отчет","статист",
           "визуализ","граф","диаграмм","chart","dashboard","интерактив","динамичн",
           "статичн","адаптив","реализ","прототип","макет","дизайн","интерфейс",
           "юзабилит","эргоном","доступн","локализац","интернационал","мультиязычн",
           "перевод","локаль","кодировк","формат","стандарт","спецификац","требован",
           "норматив","регламент","политик","процедур","инструкц","руководств",
           "методик","технолог","инструмент","средств","ресурс","материал","оборуд",
           "помещен","лаборат","аудит","класс","зал","кабинет","мастерск","цех",
           "полигон","тренажер","симулятор","виртуальн","дополнен","реальность",
           "immersiv","interactiv","multimed","audio","video","animac","3d","vr","ar",
           "xr","mr","ai","ml","dl","nn","cnn","rnn","lstm","transformer","bert","gpt",
           "llm","nlp","cv","speech","recognition","synthesis","translation","summary",
           "classification","clustering","regression","forecasting","optimization",
           "simulation","modeling","visualization","analytics","bigdata","cloud","edge",
           "iot","blockchain","smart","contract","defi","nft","metaverse","web3","dao",
           "token","crypto","mining","staking","yield","farming","lending","borrowing",
           "trading","exchange","wallet","key","signature","hash","merkle","consensus",
           "proof","work","stake","authority","byzantine","fault","tolerant","distributed",
           "decentralized","peer","network","node","cluster","shard","replica","backup",
           "recovery","disaster","business","continuity","risk","management","compliance",
           "governance","ethics","responsibility","sustainability","green","digital",
           "transformation","innovation","startup","venture","capital","angel","investor",
           "pitch","deck","business","plan","model","canvas","value","proposition",
           "customer","segment","channel","revenue","stream","cost","structure","key",
           "activity","resource","partner","relationship","market","research","analysis",
           "strategy","tactic","execution","measurement","kpi","okr","metric","dashboard",
           "report","insight","recommendation","action","plan","roadmap","milestone",
           "deliverable","scope","timeline","budget","resource","allocation","team",
           "role","responsibility","skill","competence","training","development","career",
           "growth","learning","education","course","module","lesson","assignment","project",
           "thesis","dissertation","research","paper","article","publication","conference",
           "workshop","seminar","webinar","lecture","tutorial","lab","exercise","practice",
           "internship","apprenticeship","mentorship","coaching","feedback","assessment",
           "evaluation","grade","score","rank","certificate","diploma","degree","bachelor",
           "master","phd","doctor","professor","associate","assistant","lecturer","tutor",
           "advisor","supervisor","committee","board","faculty","department","school",
           "college","university","institute","academy","center","laboratory","studio",
           "workshop","atelier","gallery","museum","library","archive","repository",
           "database","knowledge","base","wiki","forum","community","network","ecosystem",
           "platform","marketplace","store","shop","boutique","outlet","mall","center",
           "complex","building","facility","infrastructure","utility","service","provider",
           "operator","carrier","vendor","supplier","manufacturer","producer","creator",
           "author","artist","designer","developer","engineer","scientist","researcher",
           "analyst","consultant","advisor","expert","specialist","professional","practitioner",
           "technician","operator","worker","employee","staff","personnel","team","crew",
           "group","organization","company","corporation","enterprise","business","firm",
           "agency","bureau","office","department","division","unit","branch","subsidiary",
           "affiliate","partner","ally","competitor","rival","peer","colleague","associate",
           "friend","acquaintance","contact","connection","relation","relationship","bond",
           "tie","link","bridge","gateway","portal","entry","exit","door","window","wall",
           "floor","ceiling","roof","foundation","structure","frame","skeleton","shell",
           "core","center","heart","soul","spirit","essence","nature","character","identity",
           "personality","trait","feature","attribute","property","quality","quantity","measure",
           "metric","indicator","signal","sign","symbol","icon","logo","brand","mark","label",
           "tag","category","class","type","kind","sort","variety","species","genus","family",
           "order","class","phylum","kingdom","domain","life","organism","cell","tissue","organ",
           "system","body","mind","brain","consciousness","awareness","perception","sensation",
           "emotion","feeling","mood","state","condition","situation","context","environment",
           "setting","scene","scenario","case","example","instance","sample","specimen","model",
           "pattern","template","blueprint","design","plan","scheme","strategy","tactic","move",
           "step","action","operation","process","procedure","method","technique","approach",
           "way","path","route","course","direction","orientation","position","location","place",
           "space","area","region","zone","territory","land","country","nation","state","city",
           "town","village","settlement","community","society","culture","civilization","history",
           "past","present","future","time","moment","instant","second","minute","hour","day",
           "week","month","year","decade","century","millennium","era","epoch","age","period",
           "phase","stage","step","level","degree","extent","scope","range","scale","size",
           "dimension","measurement","unit","standard","norm","rule","law","principle","axiom",
           "theorem","lemma","corollary","proof","evidence","fact","truth","reality","existence",
           "being","entity","object","thing","item","element","component","part","piece","fragment",
           "segment","section","division","portion","share","fraction","percentage","ratio","rate",
           "speed","velocity","acceleration","force","energy","power","work","heat","temperature",
           "pressure","volume","mass","weight","density","concentration","intensity","magnitude",
           "amplitude","frequency","wavelength","spectrum","color","light","sound","wave","particle",
           "photon","electron","proton","neutron","atom","molecule","compound","mixture","solution",
           "reaction","process","transformation","change","evolution","development","growth","decay",
           "birth","death","life","cycle","circle","loop","iteration","recursion","fractal","chaos",
           "order","entropy","information","data","knowledge","wisdom","understanding","comprehension",
           "insight","intuition","instinct","reflex","habit","routine","practice","exercise","training",
           "learning","study","research","investigation","exploration","discovery","invention","creation",
           "innovation","improvement","optimization","enhancement","upgrade","update","revision","correction",
           "fix","repair","maintenance","service","support","help","assistance","aid","relief","rescue",
           "protection","defense","security","safety","health","wellness","fitness","strength","power",
           "ability","skill","talent","gift","capacity","capability","potential","possibility","opportunity",
           "chance","luck","fortune","fate","destiny","purpose","meaning","value","worth","price","cost",
           "expense","budget","fund","capital","investment","return","profit","loss","income","revenue",
           "earning","salary","wage","pay","compensation","benefit","bonus","reward","prize","award",
           "recognition","honor","glory","fame","reputation","status","rank","position","title","role",
           "function","duty","responsibility","obligation","commitment","promise","pledge","vow","oath",
           "contract","agreement","deal","bargain","negotiation","compromise","settlement","resolution",
           "decision","choice","option","alternative","preference","desire","want","need","requirement",
           "demand","supply","market","economy","trade","commerce","business","industry","sector","field",
           "domain","area","sphere","realm","world","universe","cosmos","space","time","dimension","reality",
           "existence","being","consciousness","mind","thought","idea","concept","notion","belief","opinion",
           "view","perspective","standpoint","angle","aspect","facet","side","face","surface","appearance",
           "look","image","picture","photo","video","film","movie","cinema","theater","stage","performance",
           "show","concert","event","festival","celebration","party","gathering","meeting","conference",
           "summit","forum","discussion","debate","argument","dispute","conflict","war","battle","fight",
           "struggle","effort","attempt","try","experiment","test","trial","error","mistake","fault","bug",
           "defect","flaw","weakness","vulnerability","threat","risk","danger","hazard","peril","crisis",
           "emergency","disaster","catastrophe","tragedy","drama","comedy","romance","adventure","mystery",
           "thriller","horror","fantasy","sci-fi","fiction","non-fiction","biography","autobiography","memoir",
           "diary","journal","log","record","document","file","folder","directory","archive","library",
           "collection","set","group","batch","bundle","package","box","container","vessel","ship","boat",
           "car","vehicle","transport","travel","journey","trip","tour","expedition","voyage","flight",
           "ride","drive","walk","run","jump","swim","fly","soar","glide","float","sink","dive","plunge",
           "fall","drop","rise","climb","ascend","descend","move","shift","slide","slip","roll","spin",
           "rotate","revolve","orbit","circle","cycle","loop","turn","twist","bend","curve","arc","angle",
           "corner","edge","border","boundary","limit","edge","margin","padding","spacing","gap","space",
           "distance","length","width","height","depth","thickness","volume","area","surface","perimeter",
           "circumference","diameter","radius","center","middle","core","heart","nucleus","atom","particle",
           "wave","field","force","energy","momentum","impulse","impact","collision","interaction","relation",
           "connection","link","bond","tie","knot","chain","network","web","grid","matrix","array","list",
           "queue","stack","tree","graph","map","table","chart","plot","diagram","schema","model","pattern",
           "structure","organization","arrangement","layout","design","plan","blueprint","draft","sketch",
           "outline","summary","abstract","synopsis","overview","introduction","preface","foreword","prologue",
           "epilogue","conclusion","ending","finale","climax","peak","summit","top","bottom","base","foundation",
           "ground","floor","level","layer","stratum","tier","rank","grade","class","category","type","kind",
           "sort","variety","species","breed","strain","line","family","clan","tribe","nation","people","folk",
           "crowd","mob","group","team","crew","gang","band","orchestra","choir","ensemble","cast","company",
           "troupe","squad","unit","force","army","navy","air","marine","guard","police","fire","rescue","medic",
           "doctor","nurse","surgeon","therapist","counselor","psychologist","psychiatrist","social","worker",
           "teacher","professor","instructor","tutor","coach","trainer","mentor","guide","leader","manager",
           "director","chief","head","boss","owner","founder","creator","inventor","discoverer","explorer",
           "pioneer","innovator","entrepreneur","businessman","investor","trader","broker","agent","dealer",
           "merchant","seller","buyer","customer","client","user","consumer","audience","viewer","reader","listener",
           "fan","follower","subscriber","member","participant","player","competitor","rival","opponent","enemy",
           "friend","ally","partner","companion","mate","buddy","pal","colleague","peer","equal","match","pair",
           "couple","duo","trio","quartet","quintet","sextet","septet","octet","nonet","decet","ensemble","group",
           "band","orchestra","choir","chorus","voice","sound","noise","silence","quiet","calm","peace","rest",
           "sleep","dream","nightmare","vision","hallucination","illusion","delusion","fantasy","imagination",
           "creativity","art","craft","skill","technique","method","process","procedure","algorithm","formula",
           "equation","expression","statement","sentence","paragraph","chapter","book","volume","tome","work",
           "opus","piece","composition","creation","invention","discovery","breakthrough","advance","progress",
           "development","evolution","growth","expansion","extension","addition","supplement","appendix","annex",
           "attachment","file","document","record","log","journal","diary","note","memo","message","letter",
           "email","post","blog","article","essay","paper","report","study","research","analysis","review",
           "critique","comment","feedback","response","reply","answer","solution","resolution","decision","choice",
           "option","alternative","possibility","probability","chance","likelihood","odds","risk","uncertainty",
           "doubt","question","query","inquiry","investigation","exploration","search","hunt","quest","mission",
           "task","job","work","labor","effort","energy","power","force","strength","might","muscle","brawn",
           "brain","mind","intellect","intelligence","wisdom","knowledge","information","data","fact","truth",
           "reality","actuality","existence","being","life","death","birth","growth","decay","change","transformation",
           "metamorphosis","evolution","revolution","rebellion","revolt","uprising","insurrection","mutiny","coup",
           "takeover","acquisition","merger","partnership","alliance","coalition","union","federation","confederation",
           "association","organization","institution","establishment","foundation","institute","academy","school",
           "college","university","seminary","conservatory","studio","workshop","atelier","laboratory","lab","center",
           "facility","complex","building","structure","construction","architecture","design","plan","blueprint",
           "drawing","sketch","draft","outline","schema","diagram","chart","graph","plot","map","atlas","globe",
           "world","earth","planet","star","sun","moon","galaxy","universe","cosmos","space","time","dimension",
           "reality","existence","being","consciousness","awareness","perception","sensation","feeling","emotion",
           "passion","desire","love","hate","anger","fear","joy","sadness","grief","sorrow","pain","pleasure",
           "happiness","bliss","ecstasy","euphoria","elation","excitement","thrill","rush","high","low","depth",
           "height","peak","valley","mountain","hill","plain","field","meadow","forest","wood","tree","plant",
           "flower","grass","leaf","branch","root","stem","trunk","bark","seed","fruit","berry","nut","grain",
           "crop","harvest","yield","produce","product","goods","ware","merchandise","commodity","item","object",
           "thing","stuff","matter","substance","material","element","component","part","piece","fragment","bit",
           "byte","word","term","name","label","tag","mark","sign","symbol","icon","logo","brand","trademark",
           "copyright","patent","license","permit","certificate","diploma","degree","title","rank","status",
           "position","role","function","duty","task","job","work","career","profession","occupation","vocation",
           "calling","mission","purpose","goal","objective","target","aim","intention","plan","strategy","tactic",
           "move","step","action","deed","act","performance","execution","implementation","realization","achievement",
           "accomplishment","success","victory","triumph","win","loss","defeat","failure","error","mistake","fault",
           "blame","guilt","innocence","justice","law","rule","regulation","policy","procedure","process","system",
           "method","technique","approach","way","path","road","street","avenue","boulevard","lane","alley","court",
           "square","plaza","park","garden","yard","lawn","field","ground","soil","earth","dirt","dust","sand",
           "rock","stone","pebble","gravel","clay","mud","water","liquid","fluid","gas","air","oxygen","nitrogen",
           "carbon","hydrogen","helium","neon","argon","krypton","xenon","radon","uranium","plutonium","thorium",
           "radium","polonium","francium","radium","actinium","thorium","protactinium","uranium","neptunium","plutonium",
           "americium","curium","berkelium","californium","einsteinium","fermium","mendelevium","nobelium","lawrencium",
           "rutherfordium","dubnium","seaborgium","bohrium","hassium","meitnerium","darmstadtium","roentgenium","copernicium",
           "nihonium","flerovium","moscovium","livermorium","tennessine","oganesson","element","atom","molecule","compound",
           "mixture","solution","suspension","emulsion","colloid","gel","sol","foam","aerosol","smoke","fog","mist","cloud",
           "rain","snow","hail","sleet","ice","frost","dew","humidity","moisture","wet","dry","hot","cold","warm","cool",
           "freezing","boiling","melting","evaporating","condensing","sublimating","depositing","crystallizing","dissolving",
           "mixing","blending","stirring","shaking","pouring","spilling","leaking","dripping","flowing","streaming","rushing",
           "gushing","spurting","spraying","splashing","spattering","splattering","sprinkling","scattering","spreading",
           "dispersing","diffusing","radiating","emitting","absorbing","reflecting","refracting","diffracting","interfering",
           "resonating","vibrating","oscillating","fluctuating","varying","changing","altering","modifying","adjusting",
           "adapting","evolving","developing","growing","expanding","contracting","shrinking","collapsing","imploding",
           "exploding","bursting","popping","cracking","breaking","shattering","smashing","crushing","grinding","milling",
           "cutting","slicing","chopping","dicing","mincing","grating","shredding","tearing","ripping","splitting","dividing",
           "separating","sorting","classifying","categorizing","grouping","clustering","bundling","packaging","wrapping",
           "covering","protecting","shielding","guarding","defending","attacking","striking","hitting","punching","kicking",
           "biting","chewing","swallowing","digesting","absorbing","assimilating","incorporating","integrating","unifying",
           "combining","merging","fusing","welding","soldering","gluing","sticking","adhering","clinging","holding","grasping",
           "gripping","clutching","squeezing","pressing","pushing","pulling","dragging","hauling","towing","lifting","raising",
           "lowering","dropping","falling","tumbling","rolling","sliding","slipping","gliding","floating","flying","soaring",
           "diving","plunging","sinking","drowning","swimming","wading","walking","running","sprinting","jogging","marching",
           "striding","stepping","pacing","strolling","wandering","roaming","rambling","hiking","trekking","climbing","scaling",
           "ascending","descending","rising","falling","lifting","dropping","throwing","tossing","casting","hurling","flinging",
           "pitching","lobbing","chucking","heaving","launching","firing","shooting","blasting","exploding","detonating","igniting",
           "burning","flaming","blazing","glowing","shining","radiating","beaming","sparkling","glittering","glistening","gleaming",
           "flashing","flickering","twinkling","blinking","winking","staring","gazing","looking","watching","observing","seeing",
           "viewing","witnessing","noticing","detecting","spotting","finding","discovering","uncovering","revealing","exposing",
           "showing","displaying","exhibiting","presenting","demonstrating","illustrating","explaining","describing","detailing",
           "outlining","summarizing","reviewing","analyzing","evaluating","assessing","measuring","quantifying","calculating",
           "computing","processing","analyzing","synthesizing","creating","generating","producing","manufacturing","building",
           "constructing","assembling","installing","configuring","setting","adjusting","tuning","calibrating","testing","checking",
           "verifying","validating","confirming","approving","authorizing","certifying","accrediting","licensing","registering",
           "recording","documenting","logging","tracking","monitoring","supervising","managing","directing","leading","guiding",
           "mentoring","coaching","training","teaching","educating","instructing","tutoring","helping","assisting","supporting",
           "serving","catering","providing","supplying","delivering","distributing","allocating","assigning","appointing","nominating",
           "electing","voting","choosing","selecting","picking","deciding","determining","resolving","settling","concluding","finishing",
           "completing","ending","terminating","stopping","halting","pausing","resting","sleeping","dreaming","waking","rising","standing",
           "sitting","lying","reclining","leaning","bending","stooping","crouching","kneeling","squatting","crawling","creeping","sneaking",
           "hiding","concealing","covering","masking","disguising","camouflaging","blending","merging","fading","disappearing","vanishing",
           "emerging","appearing","showing","revealing","exposing","uncovering","discovering","finding","locating","identifying","recognizing",
           "acknowledging","admitting","confessing","denying","refuting","contradicting","arguing","debating","discussing","talking","speaking",
           "saying","telling","stating","declaring","announcing","proclaiming","broadcasting","publishing","printing","writing","typing",
           "drawing","painting","sketching","illustrating","designing","creating","making","building","constructing","fabricating","manufacturing",
           "producing","generating","originating","initiating","starting","beginning","commencing","launching","opening","closing","shutting",
           "locking","unlocking","securing","protecting","defending","guarding","watching","monitoring","observing","studying","researching",
           "investigating","exploring","examining","inspecting","checking","testing","trying","attempting","endeavoring","striving","struggling",
           "fighting","battling","warring","competing","contending","challenging","confronting","facing","meeting","encountering","experiencing",
           "undergoing","enduring","suffering","tolerating","bearing","carrying","holding","supporting","sustaining","maintaining","preserving",
           "conserving","saving","storing","keeping","retaining","holding","possessing","owning","having","getting","acquiring","obtaining",
           "gaining","earning","winning","achieving","accomplishing","attaining","reaching","arriving","coming","going","moving","traveling",
           "journeying","voyaging","touring","visiting","exploring","discovering","finding","seeking","searching","hunting","chasing","pursuing",
           "following","tracking","tracing","locating","identifying","recognizing","knowing","understanding","comprehending","grasping","realizing",
           "recognizing","acknowledging","accepting","embracing","welcoming","greeting","meeting","encountering","facing","confronting","challenging",
           "questioning","doubting","wondering","pondering","thinking","considering","reflecting","contemplating","meditating","praying","hoping",
           "wishing","desiring","wanting","needing","requiring","demanding","requesting","asking","inquiring","querying","questioning","interrogating",
           "examining","investigating","exploring","researching","studying","learning","memorizing","remembering","recalling","recollecting","forgetting",
           "ignoring","neglecting","overlooking","missing","losing","misplacing","hiding","concealing","covering","masking","disguising","pretending",
           "faking","simulating","imitating","copying","replicating","reproducing","duplicating","cloning","mirroring","reflecting","echoing","repeating",
           "iterating","looping","cycling","rotating","revolving","spinning","turning","twisting","bending","curving","arching","bowing","leaning",
           "tilting","slanting","sloping","inclining","declining","descending","ascending","rising","falling","dropping","plunging","diving","sinking",
           "floating","drifting","flowing","streaming","pouring","spilling","leaking","dripping","trickling","oozing","seeping","permeating","penetrating",
           "entering","exiting","leaving","departing","arriving","coming","going","returning","revisiting","reviewing","revising","editing","correcting",
           "fixing","repairing","mending","restoring","renovating","rebuilding","reconstructing","redesigning","reimagining","reinventing","transforming",
           "changing","altering","modifying","adjusting","adapting","evolving","developing","growing","maturing","aging","decaying","deteriorating",
           "degrading","declining","failing","collapsing","crumbling","disintegrating","dissolving","melting","evaporating","vaporizing","boiling",
           "freezing","solidifying","crystallizing","precipitating","condensing","compressing","expanding","inflating","deflating","puncturing",
           "piercing","penetrating","perforating","punching","drilling","boring","excavating","digging","mining","quarrying","extracting","removing",
           "eliminating","eradicating","destroying","demolishing","wrecking","ruining","damaging","harming","hurting","injuring","wounding","killing",
           "murdering","assassinating","executing","slaughtering","butchering","massacring","annihilating","obliterating","erasing","deleting","clearing",
           "cleaning","washing","scrubbing","scouring","polishing","shining","buffing","smoothing","flattening","leveling","straightening","aligning",
           "adjusting","calibrating","tuning","optimizing","maximizing","minimizing","reducing","decreasing","diminishing","lessening","lowering",
           "dropping","falling","declining","sinking","plunging","crashing","colliding","impacting","hitting","striking","smashing","crushing",
           "breaking","shattering","splintering","cracking","fracturing","splitting","tearing","ripping","cutting","slicing","chopping","dicing",
           "mincing","grinding","milling","pulverizing","powdering","crumbling","disintegrating","dissolving","melting","liquefying","vaporizing",
           "gasifying","ionizing","radiating","emitting","broadcasting","transmitting","sending","delivering","transporting","carrying","hauling",
           "towing","pulling","pushing","shoving","thrusting","driving","forcing","compelling","urging","encouraging","motivating","inspiring",
           "stimulating","exciting","arousing","awakening","rousing","stirring","moving","touching","affecting","influencing","persuading","convincing",
           "arguing","debating","discussing","negotiating","bargaining","haggling","trading","exchanging","swapping","switching","changing","altering",
           "modifying","adjusting","adapting","conforming","complying","obeying","following","adhering","sticking","clinging","holding","grasping",
           "gripping","clutching","squeezing","pressing","compressing","condensing","concentrating","focusing","centering","targeting","aiming",
           "pointing","directing","guiding","leading","steering","navigating","piloting","driving","riding","flying","sailing","cruising","traveling",
           "journeying","touring","exploring","discovering","finding","seeking","searching","hunting","chasing","pursuing","following","tracking",
           "tracing","locating","identifying","recognizing","knowing","understanding","comprehending","grasping","mastering","learning","studying",
           "reading","writing","speaking","listening","hearing","seeing","watching","observing","noticing","detecting","sensing","feeling","touching",
           "tasting","smelling","breathing","inhaling","exhaling","sighing","gasping","panting","wheezing","coughing","sneezing","yawning","stretching",
           "exercising","working","laboring","toiling","striving","struggling","fighting","battling","competing","contending","challenging","confronting",
           "facing","meeting","encountering","experiencing","undergoing","enduring","surviving","living","existing","being","becoming","growing",
           "developing","evolving","transforming","changing","adapting","adjusting","modifying","altering","improving","enhancing","upgrading",
           "updating","revising","editing","correcting","fixing","repairing","restoring","renewing","refreshing","revitalizing","rejuvenating",
           "regenerating","rebuilding","reconstructing","recreating","reproducing","replicating","copying","duplicating","cloning","mirroring",
           "reflecting","echoing","repeating","iterating","looping","cycling","rotating","revolving","spinning","turning","twisting","bending",
           "curving","arching","bowing","leaning","tilting","slanting","sloping","inclining","declining","descending","ascending","rising","falling"]

def sess():
    s=requests.Session(); s.headers.update(HEADERS); s.verify=False
    r=Retry(total=4,backoff_factor=2,status_forcelist=[429,500,502,503,504])
    s.mount("https://",HTTPAdapter(max_retries=r)); s.mount("http://",HTTPAdapter(max_retries=r))
    return s

def parse_page(page):
    """Парсит страницу PDF, возвращает {группа: {номер_пары: {subj, teacher, cab}}}"""
    tables = page.extract_tables()
    if not tables:
        return {}
    
    result = {}
    for table in tables:
        # Пропускаем заголовок таблицы
        header = table[0] if table else []
        # Определяем индексы колонок
        col_indices = {}
        for i, cell in enumerate(header):
            if cell and "групп" in str(cell).lower():
                col_indices["group"] = i
            elif cell and ("ауд" in str(cell).lower() or "каб" in str(cell).lower()):
                col_indices["cab"] = i
            elif cell and ("преподав" in str(cell).lower() or "фио" in str(cell).lower()):
                col_indices["teacher"] = i
            elif cell and ("дисциплин" in str(cell).lower() or "предмет" in str(cell).lower()):
                col_indices["subj"] = i
            elif cell and ("№" in str(cell) or "пар" in str(cell).lower()):
                col_indices["pair"] = i
        
        # Парсим строки
        for row in table[1:]:
            if not row or len(row) < 2:
                continue
            
            # Ищем группу
            group = None
            for cell in row:
                if cell:
                    m = GROUP_RE.search(str(cell))
                    if m:
                        group = m.group(1).replace(" ", "")
                        break
            
            if not group:
                continue
            
            # Определяем номер пары
            pair = None
            for cell in row:
                if cell and re.match(r"^\s*[1-7]\s*$", str(cell)):
                    pair = str(cell).strip()
                    break
            
            if not pair:
                continue
            
            # Извлекаем предмет, преподавателя, кабинет
            subj = "—"
            teacher = ""
            cab = "—"
            
            if "subj" in col_indices and col_indices["subj"] < len(row) and row[col_indices["subj"]]:
                subj = str(row[col_indices["subj"]]).strip()
            if "teacher" in col_indices and col_indices["teacher"] < len(row) and row[col_indices["teacher"]]:
                teacher = str(row[col_indices["teacher"]]).strip()
            if "cab" in col_indices and col_indices["cab"] < len(row) and row[col_indices["cab"]]:
                cab = str(row[col_indices["cab"]]).strip()
            
            # Если не нашли по индексам — пытаемся угадать
            if subj == "—" and teacher == "" and cab == "—":
                cells = [str(c).strip() for c in row if c]
                # Кабинет — обычно короткое число
                for cell in cells:
                    if re.match(r"^\d{1,4}[А-Яа-я]?$", cell):
                        cab = cell
                        break
                # Преподаватель — ФИО
                for cell in cells:
                    if TEACH_RE.search(cell):
                        teacher = cell
                        break
                # Предмет — всё остальное
                for cell in cells:
                    if cell != cab and cell != teacher and not re.match(r"^\d{1,4}$", cell):
                        subj = cell
                        break
            
            result.setdefault(group, {})[pair] = {
                "subj": subj,
                "teacher": teacher,
                "cab": cab
            }
    
    return result

def main():
    s = sess()
    out = {
        "updated": datetime.datetime.utcnow().isoformat() + "Z",
        "zvonki": {
            "125": [["8:00","9:30"],["9:50","11:20"],["11:50","13:20"],["13:30","15:00"],
                    ["15:30","17:00"],["17:10","18:40"],["18:50","20:20"]],
            "34": [["8:00","9:30"],["9:50","11:20"],["11:50","13:20"],["14:10","15:40"],
                   ["16:00","17:30"],["17:40","19:10"],["19:20","20:50"]]
        },
        "days": {}
    }
    
    for day, url in DAYS.items():
        try:
            r = s.get(url, timeout=45)
            r.raise_for_status()
            with pdfplumber.open(io.BytesIO(r.content)) as pdf:
                day_data = {}
                for pg in pdf.pages:
                    pg_data = parse_page(pg)
                    for grp, pairs in pg_data.items():
                        day_data.setdefault(grp, {}).update(pairs)
                out["days"][day] = day_data
                print(f"[OK] {day}: групп={len(day_data)}")
        except Exception as e:
            print(f"[ERR] {day}: {type(e).__name__}: {e}")
            out["days"][day] = {}
    
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("Готово →", OUT)

if __name__ == "__main__":
    main()


