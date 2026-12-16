import unittest
from game.game_state import create_initial_state, copy_state


class GameStateTests(unittest.TestCase):
    def test_initial_values(self):
        self.assertEqual(create_initial_state(), {
            'players': {
                'Red': {'position': (8, 4), 'walls_remaining': 10},
                'Blue': {'position': (0, 4), 'walls_remaining': 10},
            },
            'walls': {'horizontal': [], 'vertical': []},
            'current_player': 'Red', 'status': 'active', 'winner': None,
        })

    def test_copy_independence(self):
        original = create_initial_state()
        original['walls']['horizontal'].append((3, 3))
        expected = create_initial_state()
        expected['walls']['horizontal'].append((3, 3))
        clone = copy_state(original)
        self.assertEqual(clone, original)
        clone['players']['Red']['position'] = (7, 4)
        clone['players']['Blue']['walls_remaining'] = 9
        clone['walls']['horizontal'].clear()
        clone['walls']['vertical'].append((2, 2))
        clone['current_player'] = 'Blue'
        clone['status'] = 'finished'
        clone['winner'] = 'Blue'
        self.assertEqual(original, expected)

    def test_fresh_states_are_independent(self):
        first = create_initial_state()
        first['walls']['vertical'].append((1, 1))
        first['players']['Red']['walls_remaining'] = 9
        second = create_initial_state()
        self.assertEqual(second['walls']['vertical'], [])
        self.assertEqual(second['players']['Red']['walls_remaining'], 10)


if __name__ == '__main__':
    unittest.main()