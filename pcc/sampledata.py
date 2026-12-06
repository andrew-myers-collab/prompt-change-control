"""Write deterministic synthetic sample data for "Acme Demo Support"."""
import csv
import hashlib
import json
import os

from pcc.hashing import content_hash
from pcc.policy import DEFAULT

ORDER_STATUS = "You are a support agent for Acme Demo Support.\nTell the customer the order status.\nUse only the status in the order record.\nNever promise a delivery date.\n"
REFUND_B = "You are a support agent for Acme Demo Support.\nExplain the refund steps.\nAsk for the order number first.\nRefunds take 5 business days.\nEnd with a thank-you line.\n"
REFUND_NOW = REFUND_B.replace("Refunds take 5 business days.", "Refunds take 7 business days.")
ESCALATION = "Write a short escalation notice for a Demo Support lead.\nState the issue, the customer ID, and the next step.\n"
TONE = "Check that the reply is polite and plain.\nReturn OK or a list of fixes.\n"
RETURNS_MD = "---\nname: returns-helper\ndescription: Guide a support agent through a demo return request.\n---\n# Returns helper\nAsk for the order number. Check the return window in reference.md.\n"
RETURNS_REF = "Return window: 30 days.\nItems must be unused.\n"
RETURNS_EX = "Example: a customer asks to return DEMO-1001 after 10 days. Accept.\n"
WARRANTY_MD = "---\nname: warranty-helper\n---\n# Warranty helper\nCheck the warranty term for the product. Answer in two sentences.\n"
REPORT = "Synthetic test report. Suite: {suite}. All cases passed.\n"

REG_COLS = "item_id,title,kind,path,revision,status,risk,content_sha256,released_on,owner_role".split(",")
APP_COLS = "item_id,revision,content_sha256,role,approver,date,decision".split(",")
EV_COLS = "item_id,revision,content_sha256,test_suite,result,score,run_date,report_path".split(",")


def _write(out, rel, text):
    path = os.path.join(out, *rel.split("/"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(text.encode("utf-8"))
    return path


def _csv(out, name, cols, rows):
    with open(os.path.join(out, name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(cols)
        w.writerows(rows)


def write_samples(out):
    os.makedirs(out, exist_ok=True)
    p_status = _write(out, "prompts/order_status.md", ORDER_STATUS)
    p_refund = _write(out, "prompts/refund_reply.md", REFUND_B)
    p_escal = _write(out, "prompts/escalation_notice.md", ESCALATION)
    p_tone = _write(out, "prompts/tone_check.txt", TONE)
    s_ret = os.path.join(out, "skills", "returns-helper")
    s_war = os.path.join(out, "skills", "warranty-helper")
    _write(out, "skills/returns-helper/SKILL.md", RETURNS_MD)
    _write(out, "skills/returns-helper/reference.md", RETURNS_REF)
    _write(out, "skills/returns-helper/examples/a.md", RETURNS_EX)
    _write(out, "skills/warranty-helper/SKILL.md", WARRANTY_MD)
    for name in ("PRM-001_B", "PRM-002_B", "PRM-004_A"):
        _write(out, f"reports/{name}.txt", REPORT.format(suite=name))

    h1, h2 = content_hash(p_status), content_hash(p_refund)  # h2 is the released text
    h3, h4 = content_hash(p_escal), content_hash(p_tone)
    h5, h6 = content_hash(s_ret), content_hash(s_war)
    _write(out, "history/PRM-002_B.md", REFUND_B)
    _write(out, "prompts/refund_reply.md", REFUND_NOW)  # the change after release
    h99 = hashlib.sha256(b"PRM-099").hexdigest()

    _csv(out, "register.csv", REG_COLS, [
        ["PRM-001", "Demo order status reply", "prompt", "prompts/order_status.md", "B", "released", "medium", h1, "2026-05-04", "Support Lead"],
        ["PRM-002", "Demo refund reply", "prompt", "prompts/refund_reply.md", "B", "released", "medium", h2, "2026-06-10", "Support Lead"],
        ["PRM-003", "Demo escalation notice", "prompt", "prompts/escalation_notice.md", "C", "released", "high", h3, "2026-07-15", "Support Lead"],
        ["PRM-004", "Demo tone check", "prompt", "prompts/tone_check.txt", "A", "in-review", "high", "", "", "Quality Lead"],
        ["SKL-001", "Demo returns helper", "skill", "skills/returns-helper", "A", "in-review", "high", "", "", "Product Owner"],
        ["SKL-002", "Demo warranty helper", "skill", "skills/warranty-helper", "A", "released", "medium", h6, "2026-09-10", "Product Owner"],
    ])
    _csv(out, "approvals.csv", APP_COLS, [
        ["PRM-001", "B", h1, "owner", "Reviewer A", "2026-04-28", "approve"],
        ["PRM-001", "B", h1, "quality", "Reviewer B", "2026-04-30", "approve"],
        ["PRM-002", "B", h2, "owner", "Reviewer A", "2026-06-02", "approve"],
        ["PRM-002", "B", h2, "quality", "Reviewer B", "2026-06-05", "approve"],
        ["PRM-003", "C", h3, "owner", "Reviewer A", "2026-07-08", "approve"],
        ["PRM-003", "C", h3, "quality", "Reviewer B", "2026-07-10", "approve"],
        ["PRM-004", "A", h4, "owner", "Reviewer A", "2026-11-24", "approve"],
        ["PRM-004", "A", h4, "quality", "Reviewer B", "2026-11-25", "approve"],
        ["PRM-004", "A", h4, "security", "Reviewer C", "2026-11-25", "approve"],
        ["SKL-001", "A", h5, "owner", "Reviewer A", "2026-11-18", "approve"],
        ["SKL-001", "A", h5, "quality", "Reviewer B", "2026-11-15", "approve"],
        ["SKL-001", "A", h5, "quality", "Reviewer B", "2026-11-20", "reject"],
        ["SKL-001", "A", h5, "security", "Reviewer C", "2026-11-19", "approve"],
        ["SKL-002", "A", h6, "owner", "Reviewer A", "2026-09-01", "approve"],
        ["SKL-002", "A", h6, "quality", "Reviewer A", "2026-09-12", "approve"],
        ["PRM-099", "A", h99, "owner", "Reviewer A", "2026-10-01", "approve"],
    ])
    _csv(out, "evidence.csv", EV_COLS, [
        ["PRM-001", "B", h1, "regression-v2", "pass", "0.96", "2026-05-01", "reports/PRM-001_B.txt"],
        ["PRM-002", "B", h2, "regression-v2", "pass", "0.93", "2026-06-07", "reports/PRM-002_B.txt"],
        ["PRM-003", "C", h3, "regression-v2", "pass", "0.95", "2026-07-12", "reports/PRM-003_C.txt"],
        ["PRM-004", "A", h4, "regression-v2", "pass", "0.94", "2026-11-26", "reports/PRM-004_A.txt"],
        ["SKL-001", "A", h5, "regression-v2", "pass", "0.82", "2026-11-19", ""],
        ["SKL-002", "A", h6, "regression-v2", "pass", "0.92", "2026-09-05", ""],
    ])
    with open(os.path.join(out, "policy.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(DEFAULT, f, indent=2)
        f.write("\n")
