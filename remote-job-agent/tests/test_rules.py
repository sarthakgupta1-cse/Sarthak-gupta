from jobagent.config import load_settings
from jobagent.models import QUALIFIED, REJECTED, RawJob
from jobagent.pipeline import evaluate
from jobagent.salary import FALLBACK_RATES, FX

S = load_settings()
FXR = FX(FALLBACK_RATES, "test", "test")
BASE = dict(source="Test", source_url="u", company="Acme", title="Junior Content Writer",
            location_text="Worldwide", remote=True, employment_type="Full-time")


def ev(**kw):
    return evaluate(RawJob(**{**BASE, **kw}), S, FXR)


def test_undisclosed_salary_qualifies():
    e = ev(description="Full-time remote role, open to applicants anywhere in the world.")
    assert e.decision == QUALIFIED and e.original_salary == "Not disclosed"


def test_disclosed_low_salary_still_rejected():
    assert ev(description="Pay: $300 per month.").decision == REJECTED


def test_indian_employers_excluded():
    assert ev(company="Cloud Counselage Pvt Ltd").reject_bucket == "indian_employer"
    assert ev(description="Salary: ₹30,000 per month").reject_bucket == "salary"      # INR pay judged on ₹50k
    assert ev(description="We are a startup headquartered in Bengaluru.").reject_bucket == "indian_employer"


def test_foreign_company_hiring_in_india_kept():
    e = ev(locations=["India"], location_text="India", description="US-based SaaS company hiring remotely in India.")
    assert e.decision == QUALIFIED


def test_published_but_unreadable_salary_needs_checking():
    from jobagent.models import NEEDS_VERIFICATION
    assert ev(description="Salary: INR 10,000").decision == NEEDS_VERIFICATION


def test_foreign_company_paying_inr_kept():
    assert ev(description="US company. Salary: ₹80,000 per month").decision == QUALIFIED
