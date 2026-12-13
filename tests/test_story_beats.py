"""Timing and continuity checks for optional output-time beats."""
import importlib.util
import unittest
from pathlib import Path

path = Path(__file__).resolve().parents[1] / 'skills/talking-head-editor/scripts/plan_editorial.py'
spec = importlib.util.spec_from_file_location('planner', path)
planner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(planner)


class StoryBeatTests(unittest.TestCase):
    def setUp(self):
        self.mapping = [dict(source='example.mp4', source_start=40, source_end=46,
                             output_start=0, output_end=6)]
        self.scene = dict(id='desk', role='comparison', start=0, end=6, entry='整体',
                          focus='备忘录', exit='回到回答', takeaway='分清猜测与原话',
                          assets=['line', 'note'])
        self.a = dict(id='a', asset='line', scene='desk', kind='quote',
                      action='原话留在上方', spoken=1, reveal=1, settled=1.5, end=4)
        self.b = dict(id='b', asset='note', scene='desk', kind='inference',
                      action='下方出现猜测', spoken=3.6, reveal=3.6, settled=4.0, end=5)
        self.plan = dict(fps=30, duration=6, scenes=[self.scene], beats=[self.a, self.b])

    def report(self):
        return planner.analyze(self.plan, self.mapping)

    def labels(self):
        return [x['code'] for x in self.report()['warnings']]

    def test_no_beats_preserves_previous_report(self):
        self.plan.pop('beats')
        self.assertNotIn('beats', self.report())
        self.assertEqual(self.report()['version'], '2.9')

    def test_no_titles_added_and_review_pending(self):
        r = self.report()
        self.assertEqual(r['beats'][1]['stable_frames'], 30)
        self.assertEqual(r['emphasis_texts'], [])
        self.assertEqual(r['review_queue'][-2]['id'], 'beat:b')
        self.assertEqual(r['review_queue'][-2]['status'], 'pending')
        self.assertEqual(self.labels(), [])

    def test_early_inference_ignores_spoiler_excuse(self):
        self.b.update(reveal=2, reason='已有铺垫', **{'from':'a'})
        self.assertEqual(self.labels(), ['early_inference'])
        self.assertEqual(self.report()['beats'][1]['lead_frames'], 48)

    def test_established_result_needs_basis(self):
        self.b.update(kind='result', reveal=2)
        self.assertEqual(self.labels(), ['early_reveal'])
        self.b.update(reason='动作已发生', **{'from':'a'})
        self.assertEqual(self.labels(), [])
        self.assertIn('动作已发生', self.report()['review_queue'][-2]['expected'])
        self.a.update(settled=2.2)
        self.assertEqual(self.labels(), ['early_reveal'])

    def test_rounded_away_evidence_cannot_justify_early_result(self):
        self.a.update(settled=1.59, end=1.60)
        self.b.update(kind='result', reveal=2, reason='见上一镜', **{'from':'a'})
        self.assertEqual(self.report()['beats'][0]['stable_frames'], 0)
        self.assertIn('early_reveal', self.labels())

    def test_stable_not_total_time(self):
        self.b.update(settled=4.98, min_hold=.1)
        self.assertIn('short_stable_hold', self.labels())
        self.b.update(settled=4.9)
        self.assertEqual(self.labels(), [])

    def test_one_frame_tolerance(self):
        self.b.update(reveal=3.6-1/30)
        self.assertEqual(self.labels(), [])
        self.b.update(reveal=3.6-2/30)
        self.assertEqual(self.labels(), ['early_inference'])

    def test_callback_shared_asset_and_change(self):
        self.b.update(kind='callback', **{'from':'a'})
        self.assertIn('changed_object', self.labels())
        self.b.update(asset='line', action=self.a['action'])
        self.assertEqual(self.labels(), ['repeated_action'])
        self.b.update(action='将原话与推断并列')
        self.assertEqual(self.labels(), [])

    def test_early_callback_is_not_a_new_claim(self):
        self.b.update(kind='callback', asset='line', reveal=2, **{'from':'a'})
        self.assertEqual(self.labels(), ['callback_lead'])

    def test_bad_references_and_times(self):
        for patch in [{'kind':'callback'}, {'from':'b'}, {'from':'missing'}, {'id':'a'},
                      {'end':6.2}, {'scene':'missing'}, {'asset':'other'}, {'spoken':6},
                      {'settled':3}, {'reveal':.1}, {'min_hold':-1}, {'reveal':float('nan')},
                      {'spoken':True}, {'reveal':4.001,'settled':4.003,'end':4.01}]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                self.plan['beats'][1] = {**self.b, **patch}
                self.report()

if __name__ == '__main__':
    unittest.main()
