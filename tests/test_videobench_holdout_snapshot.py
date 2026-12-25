"""Check snapshot invariants and re-fit solely on development records."""
import hashlib
import json
from pathlib import Path
import unittest
import numpy as np
from benchmark.human_eval import pairwise
from benchmark.temporal_ranker import fit_ranker, predict
from benchmark.videobench_holdout import cluster_ci

SNAPSHOT = Path(__file__).resolve().parents[1] / "benchmark" / "videobench_holdout_results.json"

class HoldoutSnapshotTests(unittest.TestCase):
    def test_exact_artifact_split_fit_and_metrics(self):
        raw = SNAPSHOT.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), "3e61935a0cd658e19c402e47aefbfc211897775568e2fb12c7f4064b46f67f94")
        data = json.loads(raw)
        rows = data["rows"]
        dev = [r for r in rows if r["split"] == "development"]
        test = [r for r in rows if r["split"] == "heldout"]
        self.assertEqual((len(rows),len(dev),len(test)),(420,252,168))
        self.assertEqual(len({r["sha256"] for r in rows}),420)
        devp, testp = ({r["prompt"] for r in group} for group in (dev,test))
        self.assertEqual((len(devp),len(testp)),(12,8))
        self.assertFalse(devp & testp)
        self.assertFalse((devp | testp) & set(data["partition"]["excluded_pilot_prompts"]))
        model = fit_ranker([r["features"] for r in dev],[r["rating"] for r in dev],[r["item"] for r in dev])
        np.testing.assert_allclose(model["weights"],data["model"]["weights"],rtol=1e-8,atol=1e-10)
        np.testing.assert_allclose(predict([r["features"] for r in rows],model),[r["ranker"] for r in rows],rtol=1e-8,atol=1e-10)
        for group,subset in (("development",dev),("heldout",test)):
            for metric in ("ranker","baseline","constant"):
                actual=pairwise(subset,metric)
                recorded=data["metrics"][group][metric]
                self.assertEqual(actual,{k:recorded[k] for k in actual})
        self.assertEqual(data["metrics"]["heldout"]["ranker"]["correct"],338)
        self.assertEqual(data["metrics"]["heldout"]["ranker"]["pairs"],462)
        np.testing.assert_allclose([cluster_ci(test,"ranker")[k] for k in ("lower","upper")],
                                   [data["metrics"]["heldout"]["ranker"]["prompt_bootstrap_95pct"][k] for k in ("lower","upper")])

if __name__=="__main__":
    unittest.main()
