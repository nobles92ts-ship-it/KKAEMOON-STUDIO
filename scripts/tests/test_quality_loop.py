import json
import os
import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio_guard import Guard, GuardError
import studio_feedback as feed
import studio_media as media


class QualityLoop(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.project=self.root/"project"
        self.project.mkdir()
        env=patch.dict(os.environ,KKAEMOON_STUDIO_RUNTIME_DIR=str(self.root/"ledger"))
        env.start()
        self.addCleanup(env.stop)

    def test_random_dispatch(self):
        # Independent state model. Include illegal operations and re-open after each step.
        for seed in range(8):
            runtime=self.root/str(seed)
            g=Guard(runtime)
            epoch=g.init(self.project,"director")["epoch"]
            rng=random.Random(seed)
            state="new"
            held=False
            attempt=1
            for i in range(80):
                action=rng.choice(["reserve","reserve","ack","acquire","release","finish","submit","retry","false_stop","wrong_actor"])
                c=dict(card="Q",epoch=epoch,revision=1,attempt=attempt,actor="qa",role="verifier",
                       pins=dict(source="1"*40,assets="none",criteria="b"*64),resources=[],scopes=[f"r{attempt}.md"])
                valid=dict(reserve=True,ack=state in ("reserved","received"),acquire=state=="received",
                           release=held and state in ("received","submitted"),finish=state!="new",
                           submit=state in ("received","submitted"),retry=state in ("finished","new"),
                           false_stop=False,wrong_actor=False)[action]
                with self.subTest(seed=seed,step=i,action=action):
                    g=Guard(runtime)
                    try:
                        if action in ("reserve","retry"):
                            nxt=attempt+(action=="retry")
                            answer=g.reserve(self.project,"director",dict(c,attempt=nxt,scopes=[f"r{nxt}.md"]))
                            self.assertEqual(answer["created"],state=="new" or action=="retry")
                            if answer["created"]:
                                attempt=nxt
                                state="reserved"
                        elif action=="ack":
                            g.ack(self.project,c)
                            state="received"
                        elif action=="acquire":
                            g.acquire(self.project,c,["screen"])
                            held=True
                        elif action=="release":
                            g.release(self.project,c,["screen"],True)
                            held=False
                        elif action=="submit":
                            f=self.project/c["scopes"][0]
                            f.write_bytes(b"report")
                            g.submit(self.project,c,f)
                            state="submitted"
                        elif action=="wrong_actor":
                            g.ack(self.project,dict(c,actor="other"))
                        else:
                            g.finish(self.project,"director",c,action=="finish","test")
                            state="finished"
                            held=False
                    except GuardError:
                        self.assertFalse(valid)
                    else:
                        self.assertTrue(valid)
                    active=g.status(self.project)["tasks"]
                    self.assertEqual(bool(active),state not in ("finished","new"))
                    if active:
                        self.assertEqual(active["Q"]["state"],state)
                        self.assertEqual("screen" in active["Q"]["held"],held)

    def test_image(self):
        from PIL import Image
        a,b=self.root/"a.png",self.root/"b.png"
        im=Image.new("RGB",(30,30))
        im.save(a)
        self.assertFalse(media.compare(a,a)["review"])
        im.putpixel((5,7),(255,255,255))
        im.save(b)
        self.assertEqual(media.compare(a,b,self.root/"out.png")["bbox"],(5,7,6,8))
        with self.assertRaises(FileExistsError):
            media.compare(a,b,a)

    def test_baseline(self):
        from PIL import Image
        from studio_acceptance import evaluate,digest
        a,b=self.root/"a.png",self.root/"b.png"
        im=Image.new("RGB",(30,30))
        im.save(a)
        im.save(b)
        criteria="@AC A screen test\n@BASE A "+digest(a.read_bytes())+" "+str(a)
        def run():
            return evaluate(criteria,"@OBS A PASS "+digest(b.read_bytes())+" b.png",self.root)
        self.assertTrue(run()["evidence_complete"])
        im.putpixel((5,7),(255,255,255))
        im.save(b)
        self.assertEqual(run()["issues"],[["A","visual_review_required"]])
        a.write_bytes(b"changed")
        self.assertEqual(run()["issues"],[["A","invalid_baseline"]])

    def test_play(self):
        p=self.root/"log"
        rows=[dict(step=i,after=dict(mode="town",tile=[i%2,0])) for i in range(1,14)]
        rows.append(dict(event="summary",steps=13))
        p.write_text("\n".join(map(json.dumps,rows)))
        self.assertEqual(media.analyze(p)["flags"],{"alternating_windows":2})
        rows[-1]["steps"]=0
        p.write_text("\n".join(map(json.dumps,rows)))
        with self.assertRaises(ValueError):
            media.analyze(p)

    def test_history(self):
        a=self.project
        b=self.root/"other"
        for provider in ("claude","codex"):
            for i in range(20):
                feed.add(a,"merge",provider+str(i),dict(actor=provider+"-worker",tag="ui",attempt=1))
        body=dict(merge="codex1",tag="ui",check="check exit",shared=False)
        self.assertTrue(feed.add(a,"defect","D",body))
        self.assertFalse(feed.add(a,"defect","D",body))
        with self.assertRaises(ValueError):
            feed.add(a,"defect","D",dict(body,shared=True))
        self.assertEqual(feed.review(b)["lessons"],[])
        feed.add(a,"defect","D2",dict(body,shared=True))
        self.assertEqual(len(feed.review(b)["lessons"]),1)
        self.assertEqual(feed.review(a,"ui")["affected"],1)
        self.assertEqual(feed.review(a,"ui")["advisory"],"claude")
        self.assertEqual(feed.review(a,"save")["advisory"],"insufficient_comparable_data")
