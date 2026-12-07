import unittest

from dqm4scraper.jsdata import extract_wmt, parse_js_list


class JsDataTest(unittest.TestCase):
    def test_object_literal(self):
        src = "{id:'3',n:'スライム',no:1,b:[{l:'スカ','t':['A-B(昼夜)']},],rs:[0,-25,125],isboss:true},"
        self.assertEqual(parse_js_list(src), [{
            "id": "3", "n": "スライム", "no": 1, "b": [{"l": "スカ", "t": ["A-B(昼夜)"]}],
            "rs": [0, -25, 125], "isboss": True,
        }])

    def test_html_in_string(self):
        src = """{t:['<a href="https://example.com/1">メダル</a>13枚',''],}"""
        self.assertEqual(parse_js_list(src)[0]["t"][0], '<a href="https://example.com/1">メダル</a>13枚')

    def test_extract(self):
        html = "<script>window.wmt={};window.wmt.monsterDatas=safeParseList(`{id:'1'}`);</script>"
        self.assertEqual(extract_wmt(html), {"monsterDatas": [{"id": "1"}]})


if __name__ == "__main__":
    unittest.main()
