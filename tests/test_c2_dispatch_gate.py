import hashlib
import json
import unittest
from datetime import date
from scripts import c2_dispatch_gate as g

TAG="a4c-v2-shared-20261214T061232Z-1"
NEXT="a4c-v2-shared-20261214T141700Z-2"
DIGEST="a"*64
def encode(o): return json.dumps(o).encode()
def fixture(tag=TAG,digest=DIGEST):
    d=encode({"meta":{"daily_target_end":"2026-12-13","weekly_complete_through":"2026-12-13",
                      "official_shared_release_tag":tag,"official_shared_sha256":digest,"v2":{"c1_release_tag":tag}}})
    s=encode({"schema":"a4c-homepage-summary-v1","source":{"daily_data_through":"2026-12-13",
             "weekly_data_through":"2026-12-13","c1_release_tag":tag,"c1_snapshot_sha256":digest}})
    h=lambda x: hashlib.sha256(x).hexdigest()
    r=dict(status="business-success",c1_release_tag=tag,c1_snapshot_sha256=digest,c1_release_bundle_sha256=digest,
           expected_data_sha256=h(d),expected_summary_sha256=h(s),pages_data_sha256=h(d),pages_summary_sha256=h(s))
    return d,s,r

class DispatchGateTests(unittest.TestCase):
    def test_two_dispatches_same_release_after_lock(self):
        d,s,r=fixture()
        self.assertEqual(g.decide(NEXT,DIGEST,d,s)[0],"full-update")
        d,s,r=fixture(NEXT)
        self.assertEqual(g.decide(NEXT,DIGEST,d,s,(d,s),[r])[0],"none")

    def test_no_current_week_no_rebuild(self):
        d,s,_=fixture()
        self.assertEqual(g.decide("",DIGEST,d,s)[0],"none")

    def test_same_provenance_without_receipt_only_verify(self):
        d,s,_=fixture()
        self.assertEqual(g.decide(TAG,DIGEST,d,s,(d,s))[:2],("repair-publication",False))

    def test_pages_mismatch_repairs_not_recalculates(self):
        d,s,r=fixture()
        self.assertEqual(g.decide(TAG,DIGEST,d,s,(b"old",s),[r])[:2],("repair-publication",True))

    def test_active_verifier_waits(self):
        d,s,_=fixture()
        self.assertEqual(g.decide(TAG,DIGEST,d,s,active_verify=True)[0],"wait")

    def test_bad_receipt_never_proves_success(self):
        d,s,r=fixture()
        r["c1_release_bundle_sha256"]="b"*64
        self.assertEqual(g.decide(TAG,DIGEST,d,s,(d,s),[r])[0],"repair-publication")

    def test_bad_local_or_new_digest_rebuilds(self):
        d,s,_=fixture()
        self.assertEqual(g.decide(TAG,"b"*64,d,s)[0],"full-update")
        self.assertEqual(g.decide(TAG,DIGEST,d,b"{}")[0],"full-update")
        self.assertEqual(g.decide(TAG,DIGEST,d,s,force=True)[0],"full-update")

    def test_release_namespace_draft_cycle_and_force(self):
        rows=[dict(tagName=TAG,publishedAt="2026-12-14T06:12:32Z",isDraft=False,isPrerelease=False),
              dict(tagName=NEXT,publishedAt="2026-12-14T14:17:00Z",isDraft=True,isPrerelease=False)]
        self.assertEqual(g.select_release(rows,date(2026,12,15)),TAG)
        self.assertEqual(g.select_release(rows,date(2026,12,21)),"")
        self.assertEqual(g.select_release(rows,date(2026,12,21),True),TAG)
        self.assertEqual(g.release_digest(dict(tag_name=TAG,draft=False,prerelease=False,published_at="2026-12-14",assets=[dict(name="official_13_20.csv.gz",digest="sha256:"+DIGEST)]),TAG),DIGEST)
        with self.assertRaises(ValueError):
            g.release_digest(dict(tag_name=TAG,draft=True),TAG)
