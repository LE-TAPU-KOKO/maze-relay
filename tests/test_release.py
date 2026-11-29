import asyncio
import json
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from harness.release import serve,Task
from harness.store import Ledger
from harness.tasks import normalize,shortest,verify
from harness.runtime import Worker, settings

class MazeVerification(unittest.TestCase):
    def test_alternative_shortest_path(self):
        grid=normalize("S  \n   \n  G")
        for prediction in ["Soo  o  G","S  o  ooG"]:
            path,reason=verify(grid,prediction,shortest(grid))
            self.assertEqual((len(path),reason),(5,"verified"))
        self.assertFalse(verify(grid,"Soooooooo",shortest(grid))[0])

    def test_rectangles_invalid_symbols_and_unreachable(self):
        for raw in ["S#\n #G", "S?     G ", "SS  G    ", "SG"]:
            with self.assertRaises(ValueError):normalize(raw)
        self.assertEqual(shortest(normalize("S##\n###\n##G")),[])

    def test_weighted_detour(self):
        grid=normalize("S9G\n   \n###")
        self.assertEqual(shortest(grid),[0,3,4,5,2])

class ReleaseContract(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.exp=SimpleNamespace(id=7,in_experiment=True)
        self.flag=SimpleNamespace(value="spelling",enabled=True,variant="blue",experiment=self.exp)
        self.flags=Mock()
        self.flags.get_flag.return_value=self.flag
        self.sdk=Mock()
        self.sdk.get_experiment_flag.return_value=self.flag
        self.worker=AsyncMock()
        self.worker.infer.return_value={"prediction":"yx","iterations":1,"model_ms":1}
        self.persist=Mock()
        self.claim=Mock(return_value=True)

    async def dispatch(self,eligible=True,deadline=None):
        r={"id":"trial","enrolled":False,"converted":False}
        def verify_text(text,result,expected):
            return (result,"verified") if result==expected else ("","incorrect")
        await serve(sdk=self.sdk,flags=self.flags,feature="spelling_route",identity="test",
                    traits={},allow_enrollment=eligible,claim=self.claim,workers={"spelling":self.worker},
                    task=Task(verify_text,lambda text,answer:answer),payload="xy",proof="yx",
                    deadline=time.monotonic()+10 if deadline is None else deadline,receipt=r,persist=self.persist)
        return r

    async def test_custom_task_conversion(self):
        r=await self.dispatch()
        self.assertEqual((r["served"],r["path"],r["converted"]),("spelling","yx",True))
        self.worker.infer.assert_awaited_once()
        self.assertEqual(self.worker.infer.call_args.args[0],"xy")

    async def test_replay_and_unenrolled_do_not_expose(self):
        self.claim.return_value=False
        for allowed in [False,True]:
            r=await self.dispatch(allowed)
            self.assertFalse(r["converted"])
        self.sdk.get_experiment_flag.assert_not_called()

    async def test_assignment_exception_rescues_without_guessing(self):
        self.sdk.get_experiment_flag.side_effect=RuntimeError
        r=await self.dispatch()
        self.assertEqual((r["served"],r["enrolled"],r["reason"]),("rescue",False,"assignment_unavailable"))

    async def test_invalid_late_and_unknown_routes(self):
        late=await self.dispatch(deadline=0)
        self.assertEqual((late["served"],late["converted"]),("rescue",False))
        self.worker.infer.return_value={"prediction":"bad"}
        bad=await self.dispatch()
        self.assertTrue(bad["enrolled"])
        self.assertEqual(bad["reason"],"incorrect")
        self.flag.value="unknown"
        self.assertEqual((await self.dispatch())["reason"],"unknown_or_disabled_route")

    async def test_custom_worker_process(self):
        worker=Worker("spelling",{"entry":"examples.custom-adapter.reverse_spelling:ReverseSpelling"})
        try:
            r=await worker.infer("radio",time.monotonic()+10)
            self.assertEqual(r["prediction"],"oidar")
        finally:
            await worker.stop()

class DurableReceipts(unittest.TestCase):
    def test_replays_isolation_and_restart(self):
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"db"
            ledger=Ledger(path)
            r={"id":"a","identity":"private","enrolled":True,"experiment":1,"status":"running","served":"model","converted":True}
            self.assertIsNone(ledger.begin(r,"fp"))
            self.assertEqual(ledger.begin(r,"fp")["id"],"a")
            self.assertTrue(ledger.first("1","private","a"))
            self.assertFalse(ledger.first("1","private","b"))
            with self.assertRaises(ValueError):ledger.begin(r,"different")
            ledger.save(r)
            self.assertEqual(ledger.events(0,"someone-else"),[])
            ledger.delivered(r)
            with ledger.db() as db:self.assertEqual(db.execute("select count(*) from outbox").fetchone()[0],0)
            self.assertEqual(Ledger(path).recent("private")[0]["status"],"interrupted")

    def test_rescue_outbox_and_windows_loopback_normalization(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td:
            state=Path(td)
            (state/"sdk.json").write_text(json.dumps({"key":"k","url":"http://localhost:8000"}))
            with patch("harness.runtime.STATE",state), patch("harness.runtime.os.name","nt"):
                self.assertEqual(settings()["url"],"http://127.0.0.1:8000")
            (state/"sdk.json").write_text(json.dumps({"key":"k","url":"http://flagsmith:8000"}))
            with patch("harness.runtime.STATE",state), patch("harness.runtime.os.name","nt"):
                self.assertEqual(settings()["url"],"http://flagsmith:8000")
            ledger=Ledger(state/"db")
            rescue={"id":"b","identity":"private","enrolled":True,"experiment":2,"status":"complete","served":"rescue","converted":False}
            ledger.begin(rescue,"fp2")
            ledger.save(rescue,final=True)
            self.assertEqual(Ledger(state/"db").recent("private"),[rescue])
            ledger.delivered(rescue)
            with ledger.db() as db:
                events=[row[0] for row in db.execute("SELECT event FROM outbox WHERE run='b'").fetchall()]
            self.assertEqual(events,["solver_rescue_used"])

if __name__=="__main__":unittest.main()
