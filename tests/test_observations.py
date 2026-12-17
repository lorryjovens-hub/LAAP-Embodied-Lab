import unittest
from laap_embodied.observations import from_ros2, from_lerobot, ObservationWindow

class ObservationTests(unittest.TestCase):
    def test_ros(self):
        s=from_ros2("arm",1,10,{"name":["b","a"],"position":[2,1]})
        self.assertEqual(s.positions,(("a",1.0),("b",2.0)))
        self.assertEqual(s.unit,"rad")
    def test_duplicate(self):
        with self.assertRaises(ValueError):
            from_ros2("arm",1,10,{"name":["a","a"],"position":[1,2]})
    def test_nonfinite(self):
        with self.assertRaises(ValueError):
            from_lerobot("arm",1,10,{"a.pos":float("nan")},unit="deg")
    def test_lerobot(self):
        s=from_lerobot("arm",1,10,{"a.pos":2,"camera":"ignored"},unit="deg")
        self.assertEqual(s.positions,(("a",2.0),))
    def test_replay_and_expiry(self):
        w=ObservationWindow()
        s=from_ros2("arm",1,10,{"name":["a"],"position":[1]})
        w.accept(s)
        self.assertEqual(w.read("arm","ros2",now=11,max_age=2),s)
        with self.assertRaises(ValueError): w.accept(s)
        with self.assertRaises(ValueError): w.read("arm","ros2",now=13,max_age=2)
        with self.assertRaises(ValueError): w.read("arm","ros2",now=9,max_age=2)
