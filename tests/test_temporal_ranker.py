import unittest
import numpy as np
from benchmark.temporal_ranker import FEATURES, features, fit_ranker, predict
from benchmark.videobench_holdout import split, cluster_ci

class TemporalRankerTests(unittest.TestCase):
    def test_constant_video_has_zero_features(self):
        f = features(np.full((8,180,320),127,np.uint8))
        np.testing.assert_array_equal(f,np.zeros(len(FEATURES)))

    def test_translation_search_lowers_residual(self):
        frames = np.zeros((8,180,320),np.uint8)
        for i, frame in enumerate(frames):
            frame[60:120,80+4*i:120+4*i] = 255
        f = dict(zip(FEATURES,features(frames)))
        self.assertGreater(f["raw_change_mean"],0)
        self.assertLess(f["aligned_residual_mean"],f["raw_change_mean"])
        self.assertGreater(f["shift_speed"],0)
        self.assertAlmostEqual(f["shift_jerk"],0)

    def test_experimental_ranker_fit_and_predict(self):
        x = np.zeros((6,len(FEATURES)))
        x[:,0] = [0,1,2,0,1,2]
        y = [1,2,3,2,3,4]
        model = fit_ranker(x,y,[0,0,0,1,1,1])
        score = predict(x, model)
        self.assertTrue(np.all(np.diff(score[:3])>0))
        self.assertTrue(np.isfinite(score).all())
        self.assertEqual(len(model["weights"]),len(FEATURES))
        pred = predict(np.zeros((2,len(FEATURES))), model)
        self.assertEqual(pred[0],pred[1])

    def test_split_disjoint_and_excludes_entire_pilot_prompts(self):
        data = [{"prompt_en": f"prompt-{i}"} for i in range(40) for _ in range(3)]
        p = split(data)
        self.assertEqual(p,split(data))
        s = [set(p[k]) for k in ("excluded_pilot_prompts","development_prompts","heldout_prompts")]
        self.assertEqual([len(x) for x in s],[4,12,8])
        self.assertFalse(s[0]&s[1] or s[0]&s[2] or s[1]&s[2])
        self.assertEqual(len(p["development_items"]),36)
        self.assertEqual(len(p["heldout_items"]),24)
        for i in p["development_items"]+p["heldout_items"]:
            self.assertNotIn(data[i]["prompt_en"],s[0])

    def test_prompt_resampling_constant_baseline(self):
        rows = [{"prompt":p,"item":p,"rating":r,"score":0.}
                for p in ("a","b","c") for r in (1,2,3)]
        result=cluster_ci(rows,"score")
        self.assertEqual(result["lower"],.5)
        self.assertEqual(result["upper"],.5)
        self.assertEqual(result["unit"],"prompt")

if __name__ == "__main__":
    unittest.main()
