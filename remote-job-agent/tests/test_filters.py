from jobagent.config import load_settings
from jobagent.filters import OK, REJECT, UNCLEAR, check_employment, check_experience, check_location
from jobagent.models import RawJob
from jobagent.classify import category_for, title_is_relevant

EXP = {"max_years_any": 1, "max_years_if_fresher_ok": 2}   # logic tests use the original strict rule
LIVE = load_settings()["experience"]


def job(**kw):
    base = dict(source="Test", source_url="https://x.test/1", company="Acme", title="Content Writer")
    base.update(kw)
    return RawJob(**base)


def test_categories():
    assert category_for("SEO Content Writer") == "SEO and Growth"
    assert category_for("Junior Copywriter") == "Content Writing"
    assert category_for("Social Media Executive") == "Social Media"
    assert category_for("Affiliate Marketing Manager") == "Affiliate Marketing"
    assert category_for("Email Marketing Specialist") == "Digital Marketing"
    assert category_for("Brand Marketing Associate") == "Other Marketing Roles"
    assert not title_is_relevant("Senior Software Engineer, Growth")
    assert not title_is_relevant("Account Executive")
    assert not title_is_relevant("Content Moderator")


def test_location_india_listed():
    v, *_ = check_location(job(locations=["India"], remote=True))
    assert v == OK


def test_location_worldwide_but_us_only_in_text():
    v, _, india, reason = check_location(job(location_text="Anywhere in the World",
                                             description="This role is remote but you must be based in the United States."))
    assert v == REJECT and india == "No"


def test_location_restricted_list():
    v, *_ = check_location(job(locations=["United States", "Canada"], remote=True))
    assert v == REJECT


def test_location_hybrid():
    v, *_ = check_location(job(location_text="Hybrid - Bengaluru"))
    assert v == REJECT


def test_location_unknown_is_unclear():
    v, *_ = check_location(job(location_text="", description="Join our remote team."))
    assert v == UNCLEAR


def test_location_authorized_to_work():
    v, *_ = check_location(job(location_text="Worldwide", description="Candidates must be authorized to work in the US."))
    assert v == REJECT


def test_employment():
    assert check_employment(job(employment_type="Full-Time"))[0] == OK
    assert check_employment(job(employment_type="Part-Time"))[0] == REJECT
    assert check_employment(job(title="Marketing Intern"))[0] == REJECT
    assert check_employment(job(employment_type="Freelance"))[0] == REJECT
    assert check_employment(job(employment_type="Contract"))[0] == UNCLEAR
    assert check_employment(job(employment_type="Full-time contractor"))[0] == OK
    assert check_employment(job(employment_type="Full-time", description="This is a commission-only role"))[0] == REJECT


def test_experience():
    assert check_experience(job(title="Senior Content Writer"), EXP)[0] == REJECT
    assert check_experience(job(description="1+ years of experience in writing"), EXP)[0] == OK
    assert check_experience(job(description="2+ years of experience. Freshers with strong samples welcome."), EXP)[0] == OK
    assert check_experience(job(description="2+ years of experience in content"), EXP)[0] == REJECT
    assert check_experience(job(description="5+ years of experience"), EXP)[0] == REJECT
    assert check_experience(job(title="Junior Copywriter"), EXP)[0] == OK
    assert check_experience(job(title="Social Media Manager"), EXP)[0] == UNCLEAR
    assert check_experience(job(description="Founded 10 years ago, we have experience..."), EXP)[0] == OK


def test_part_time_title_beats_board_type():
    assert check_employment(job(title="Part-Time Digital Marketing Specialist", employment_type="Full-Time"))[0] == REJECT


def test_mid_level_text_is_unclear():
    assert check_experience(job(title="Marketing Coordinator", description="Experience: Mid-level experience in marketing."), EXP)[0] == UNCLEAR


def test_years_in_field_counts_as_experience():
    assert check_experience(job(description="Requirements - 4+ years in content marketing or editorial management"), EXP)[0] == REJECT


def test_strictest_years_requirement_wins():
    d = "1+ years with HubSpot. Required: 3+ years in marketing automation."
    assert check_experience(job(description=d), EXP)[0] == REJECT


def test_optional_and_salary_band_years_ignored():
    d = "Requirements: 1+ years in email marketing. Good to have: 3+ years in CRM marketing."
    assert check_experience(job(description=d), EXP)[0] == OK
    d2 = "1 year of experience required. Salary: Entry Level (1-3 years of experience) up to INR 40,000; Intermediate Level (3-5 years of experience)"
    assert check_experience(job(description=d2), EXP)[0] == OK


def test_live_rule_accepts_up_to_three_years():
    assert check_experience(job(description="3+ years of experience in content marketing"), LIVE)[0] == OK
    assert check_experience(job(description="4+ years of experience in content marketing"), LIVE)[0] == REJECT
    assert check_experience(job(title="Senior Content Writer"), LIVE)[0] == REJECT


def test_more_restriction_phrasings():
    assert check_location(job(location_text="Anywhere in the World",
                              description="Headquarters: San Francisco, CA, or Remote within Canada or United States"))[0] == REJECT
    assert check_location(job(location_text="Anywhere in the World",
                              description="This role will be fully remote and based in the United States."))[0] == REJECT


def test_region_in_title():
    assert check_location(job(title="Growth Manager (Taiwan)", location_text="Worldwide"))[0] == REJECT
    assert check_location(job(title="Affiliate Manager, Southeast Asia", location_text="Worldwide"))[0] == REJECT
    assert check_location(job(title="Content Writer (India)", locations=["India"], remote=True))[0] == OK
    assert check_location(job(title="Content Writer (Remote)", location_text="Worldwide"))[0] == OK
    assert not title_is_relevant("Marketing Designer")


def test_creator_programs_excluded():
    assert not title_is_relevant("HackerRank Creator Program")
    assert not title_is_relevant("Brand Ambassador")
