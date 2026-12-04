"""Does the Word report builder work on this PC?    py selftest.py [--work DIR]"""
import argparse
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))


def main(work):
    import docx
    import report_example
    out = report_example.build(os.path.join(work, "selftest_report.docx"))
    d = docx.Document(out)
    text = d.element.xml
    tests = {"file written": os.path.getsize(out) > 20000, "no template marks left": "@@" not in text, "equations": text.count("<m:oMath") > 0,
             "table": len(d.tables) > 0, "picture": len(d.inline_shapes) > 0}
    for k, v in tests.items():
        print(f"{'PASS' if v else 'FAIL'}  {k}")
    print("ALL PASS" if all(tests.values()) else "SOME TESTS FAILED", out)
    return 0 if all(tests.values()) else 1


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--work", default=os.path.join(tempfile.gettempdir(), "common_selftest"))
    w = a.parse_args().work
    os.makedirs(w, exist_ok=True)
    sys.exit(main(w))
