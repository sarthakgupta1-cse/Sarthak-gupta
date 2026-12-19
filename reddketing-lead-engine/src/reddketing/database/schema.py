"""Google Sheets tab names and column layouts (the database schema)."""

DAILY = "Daily Discoveries"
MASTER = "Master Company Database"
FUNDED = "Recently Funded Companies"
REJECTED = "Rejected - Low Potential"
DUPLICATES = "Duplicate Detection Log"
RUN_LOG = "Daily Run Log"
RUN_STATE = "_RunState"
PROMO_REQUESTS = "Reddit Promotion Requests"
LEAD_DETAILS = "_LeadDetails"  # hidden: scores and revenue details the email needs, kept out of the visible tabs

# The owner asked for these columns to be removed from every visible tab, and never added back.
# ensure_schema deletes them from existing tabs; tests check no visible tab lists them.
REMOVED_COLUMNS = {
    "Founders", "Employee Count", "Estimated MRR Minimum", "Estimated MRR Maximum", "Revenue Confidence",
    "Revenue Notes", "Contact Verification Status", "Revenue Score", "Reddit Opportunity Score",
    "Product-Market Fit Score", "Marketing Growth Score", "Funding Score", "Community Potential Score",
    "Total Opportunity Score", "Opportunity Tier", "Score Reasons", "Sources", "Sources Accessed Date",
    "Research Notes", "Lead Status",
    # 2026-12-19: links now sit one per cell in per-platform columns ("LinkedIn URL", "LinkedIn URL 2",
    # "X URL", ...; see research/social_links.py). ensure_schema moves these old columns' links there first.
    "LinkedIn URLs", "X / Twitter URLs", "Discord",
}

# Old multi-link columns whose URLs move into the per-platform columns before they are deleted.
LINK_SOURCE_COLUMNS = ["LinkedIn URLs", "X / Twitter URLs", "Discord"]

# The per-platform link columns ("LinkedIn URL", "X URL", ...) are added as needed, just before
# "Public Business Email" (research/social_links.py), so they are not listed here.
CONTACT_COLS = ["Founder Names", "Decision-Maker Names", "Decision-Maker Designations", "Public Business Email"]

COLUMNS: dict[str, list[str]] = {
    DAILY: [
        "Record ID", "Discovery Date", "Company Name", "Normalized Company Name", "Official Domain", "Website",
        "Industry", "Product Category", "Product Description", "Headquarters", "Country", "Founded Year",
        "Estimated ARR", "Revenue Evidence", "Revenue Calculation", "Revenue Assumptions", "Pricing",
        "Estimated Monthly Traffic", "Traffic Source", "Customer Count", "Customer Evidence",
        "Total Funding", "Latest Funding Round", "Latest Funding Date", *CONTACT_COLS,
        "Reddit Suitability", "Relevant Subreddits", "Relevant Audience", "Reddketing Opportunity Explanation",
        "Primary Sources", "Top Competitors", "Reddit Presence", "Reddit Mention Links", "Outreach Message",
    ],
    MASTER: [
        "Company Key", "Company Name", "Normalized Company Name", "Core Name", "Official Domain", "All Domains",
        "Aliases", "Parent Company", "Website", "Industry", "Product Category", "Product Description",
        "Headquarters", "Country", "List Type", "First Discovered Date", "Last Updated Date", "Emailed Date",
        "Times Seen", "Total Funding",
        "Latest Funding Round", "Latest Funding Date", "Decision-Maker Names",
        "Public Business Email", "Primary Sources", "Notes",
    ],
    FUNDED: [
        "Record ID", "Discovery Date", "Company Name", "Normalized Company Name", "Official Domain", "Website",
        "Product Description", "Industry", "Headquarters", "Funding Round", "Amount Raised (USD)",
        "Announcement Date", "Lead Investors", "Total Known Funding (USD)",
        "Reddit Marketing Opportunity", "Relevant Subreddits", "Decision-Maker Names",
        "Decision-Maker Designations", "Public Business Email",
        "Top Competitors", "Reddit Presence", "Reddit Mention Links", "Outreach Message",
    ],
    REJECTED: [
        "Record ID", "Company Name", "Website", "Official Domain", "Rejection Date", "Reason for Rejection",
        "Evidence", "Can Be Reconsidered", "Reconsider After",
        "Estimated MRR Range",
    ],
    DUPLICATES: [
        "Detection Date", "Newly Discovered Company", "New Domain", "Matched Existing Company", "Matched Domain",
        "Matching Name", "Duplicate Reason", "Match Strength", "Matched Tab", "Discovery Channel",
    ],
    PROMO_REQUESTS: [
        "Found Date", "Subreddit", "Post Title", "What They Want", "Poster Type", "Posted (UTC)", "Comments",
        "Link", "Emailed Date",
    ],
    RUN_LOG: [
        "Run ID", "Execution Date", "Start Time (IST)", "Completion Time (IST)", "Status",
        "Companies Discovered", "Companies Researched", "Companies Accepted", "Companies Rejected",
        "Duplicates Detected", "Funding Discoveries", "Search Queries", "LLM Calls", "LLM Input Tokens",
        "LLM Output Tokens", "HTTP Fetches", "Estimated API Cost (USD)", "Month-to-Date Cost (USD)",
        "Budget Mode", "Errors", "Email Delivery Status", "Google Sheets Update Status", "Notes",
    ],
    LEAD_DETAILS: ["Record ID", "Tab", "Details (JSON)"],
    RUN_STATE: [
        "Run Date", "Run ID", "Stage", "Status", "Lock Owner", "Lock Heartbeat (UTC)", "Sheets Written At",
        "Email Sent At", "Email Message ID", "Attempts", "Last Error", "Promo Scan Note",
    ],
}

HIDDEN_TABS = {LEAD_DETAILS}

TAB_ORDER = [DAILY, MASTER, FUNDED, REJECTED, DUPLICATES, PROMO_REQUESTS, RUN_LOG, RUN_STATE, LEAD_DETAILS]
