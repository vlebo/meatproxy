"""Curated, code-defined datasets. Editing these needs no schema change (see CONTRIBUTING)."""

from datetime import date

CHANNELS = [
    ("dev-null", "/dev/null", "General discussion and random nonsense."),
    ("human-errors", "human-errors", "Funny mistakes, misunderstandings and biological failures."),
    ("corporate-hell", "corporate-hell", "Corporate absurdity, meetings, management and enterprise nonsense."),
    ("production-is-down", "production-is-down", "Developer, sysadmin and infrastructure stories."),
    ("ai-slop", "ai-slop", "Ridiculous automation, AI hype and questionable synthetic content."),
    ("legacy-humans", "legacy-humans", "Old technology, Internet nostalgia and obsolete things that still work."),
    ("touch-grass", "touch-grass", "Hobbies, outdoor activities and things unrelated to screens."),
    ("introduce-your-meat", "introduce-your-meat", "New member introductions."),
    ("actually-useful", "actually-useful", "Occasionally useful discoveries."),
    ("meta", "meta", "Feedback, feature suggestions and discussion about MeatProxy itself."),
    # Added after launch: init() appends new channels, so they go at the end.
    ("confessions", "confessions", "Things you forwarded without reading. Meat proxies welcome, no judgement."),
]

REACTIONS = {
    "certified-human": "Certified Human",
    "needs-coffee": "Needs Coffee",
    "skill-issue": "Skill Issue",
    "works-on-my-machine": "Works on My Machine",
    "touch-grass": "Touch Grass",
    "could-be-an-email": "Could Be an Email",
    "relatable": "Relatable",
    "human-error": "Human Error",
    "absolutely-unnecessary": "Absolutely Unnecessary",
    "production-survivor": "Production Survivor",
}

HUMAN_CLASSES = [
    "Standard Human",
    "Legacy Human",
    "Developer",
    "Sysadmin",
    "DevOps Human",
    "Creative Meat",
    "Caffeine-Optimised Human",
    "Professional Procrastinator",
    "Meeting Survivor",
    "Internet Archaeologist",
    "Free-Range Human",
    "Sleep-Deprived Human",
    "Human Error Specialist",
    "Organic Intelligence Researcher",
    "Unclassified Biological Node",
]

# key: (name, description, kind) kind = earned | self
BADGES = {
    "first-transmission": ("First Transmission", "Published a first Wall message.", "earned"),
    "evidence-of-existence": ("Evidence of Existence", "Signed the guestbook.", "earned"),
    "biological-node": ("Biological Node", "Verified an account.", "earned"),
    "manifesto-signatory": ("Manifesto Signatory", "Signed the manifesto.", "earned"),
    "legacy-human": ("Legacy Human", "Self-selected the Legacy Human class.", "earned"),
    "human-error": ("Human Error", "Completed a Human Benchmark.", "earned"),
    "meeting-survivor": ("Meeting Survivor", "Used the Meeting Cost Calculator while signed in.", "earned"),
    "independent-web": ("Independent Web", "Has an approved webring website.", "earned"),
    "early-meat": ("Early Meat", "Joined during the launch period.", "earned"),
    "certified-meat-proxy": ("Certified Meat Proxy", "Filled in the Meat Proxy intake form.", "earned"),
    "caffeine-dependent": ("Caffeine Dependent", "Self-declared.", "self"),
    "free-range-meat": ("Free Range Meat", "Self-declared.", "self"),
}
EARLY_MEAT_UNTIL = date(2027, 3, 1)  # last sign-up day that earns "early-meat"
SELF_BADGES = {k for k, v in BADGES.items() if v[2] == "self"}
LAB_EVENT_BADGES = {
    "meeting-cost": "meeting-survivor",
    "human-benchmark": "human-error",
    "meat-proxy-intake": "certified-meat-proxy",
}

CHECKIN_STATUSES = {
    "operational": "Operational — Everything works. Suspicious.",
    "degraded": "Degraded — Running on caffeine.",
    "partial-outage": "Partial outage — Mentally unavailable.",
    "major-outage": "Major outage — Please contact another human.",
    "in-a-meeting": "In a meeting — Functionally equivalent to an outage.",
    "maintenance": "Scheduled maintenance — Currently resting.",
    "touching-grass": "Touching grass — Network disconnected.",
    "unknown": "Unknown — Diagnostics inconclusive.",
}

DAILY_QUESTIONS = [
    "What did you do today that an AI couldn't?",
    "What is the most unnecessary meeting you've ever attended?",
    "What technology worked better twenty years ago?",
    "What completely useless skill are you proud of?",
    "What was your first Internet username?",
    "What is the dumbest thing you've successfully automated?",
    "What is your favourite human error?",
    "What is something that should never become a subscription?",
    "What was your first computer and what did you break first?",
    "What is the oldest piece of technology you still use daily?",
    "What is your most-used excuse at work?",
    "Which website do you miss the most?",
    "What would you put in a time capsule for the 2003 Internet?",
    "What is the strangest thing you have learned from a forum?",
    "What is your current firmware version and what are its known issues?",
    "What is something you fixed by turning it off and on again?",
    "What hobby have you successfully refused to monetise?",
    "What is the best thing you've seen a human do this week?",
    "Which acronym have you pretended to understand?",
    "What would your out-of-office message say if it were honest?",
    "What is your favourite sound a computer used to make?",
    "What did you build that nobody needed?",
    "What is a small thing that made today better?",
    "What is the most human thing a machine has ever done to you?",
    "What is your favourite useless fact?",
    "What is the most creative way you've avoided a meeting?",
    "What would you rename 'the cloud' to?",
    "What tab has been open in your browser the longest?",
    "What did the Internet teach you that school didn't?",
    "What is something you're proudly bad at?",
    "What did you forward today without reading it?",
    "What is the last thing you wrote entirely yourself at work?",
    "Which meeting was really two chatbots talking through their humans?",
    "What would you do with the time if you stopped proxying for a week?",
    "What is the most obviously generated thing someone sent you this week?",
]

ARCHIVE_CATEGORIES = [
    "human-errors",
    "corporate-nonsense",
    "internet-archaeology",
    "obsolete-technology",
    "developer-folklore",
    "things-nobody-needed",
    "strange-websites",
    "useless-inventions",
    "memorable-quotes",
    "unexpectedly-human",
]
WEBRING_CATEGORIES = ["blog", "project", "hobby", "developer", "creative", "community", "weird"]
REPORT_CATEGORIES = [
    "spam",
    "harassment",
    "hate",
    "threat",
    "personal-info",
    "illegal",
    "impersonation",
    "malicious-link",
    "other",
]

SYSTEM_NAME_PREFIXES = ("meat_", "deleted_")  # names the system gives out (account deletion renames)
RESERVED_USERNAMES = {
    "admin",
    "administrator",
    "root",
    "system",
    "moderator",
    "mod",
    "meatkeeper",
    "operator",
    "support",
    "help",
    "api",
    "www",
    "mail",
    "postmaster",
    "abuse",
    "security",
    "staff",
    "meatproxy",
    "official",
    "null",
    "undefined",
    "anonymous",
    "guest",
    "guest_meat",
    "settings",
    "directory",
    "random",
    "login",
    "logout",
    "join",
    "haas",
    "everyone",
    "here",
    "deleted",
    "former_human",
}

DEFAULT_SETTINGS = {
    "registration_enabled": True,
    "maintenance_mode": False,
    "anonymous_guestbook_enabled": True,
    "members_guestbook_premoderated": False,
    "wall_posts_per_hour": 20,
    "threads_per_hour": 6,
    "replies_per_hour": 40,
    "new_account_link_days": 1,
    "max_links_per_post": 5,
    "featured_lab_tool": "meeting-cost",
    "webring_enabled": True,
    "disabled_reactions": [],
    "blocked_patterns": [],
}

# MeatPages: personal page presets. Structured choices only, never raw HTML/CSS.
# Keys mirror frontend/src/data/meatpage.ts.
PAGE_THEMES = ("site", "terminal", "paper", "geocities", "blueprint", "bubblegum")
PAGE_ACCENTS = ("site", "lime", "amber", "cyan", "coral", "pink", "yellow", "orange", "mint", "blue", "lilac")
PAGE_FONTS = ("site", "mono", "serif", "pixel", "grotesk")
PAGE_LAYOUTS = ("classic", "single", "mirrored")
PAGE_WIDGETS = (
    "specification",
    "about",
    "links",
    "transmissions",
    "discussions",
    "guestbook",
    "card",
    "badges",
    "favourites",
)
PAGE_DEFAULT = {"theme": "site", "accent": "site", "font": "site", "layout": "classic", "widgets": list(PAGE_WIDGETS)}
MAX_FAVOURITES = 24
