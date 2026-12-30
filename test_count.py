"""What every test needs: it counts the checks and says what is wrong.     count = Count("files"); ok = count.ok; ... return count.end()"""


class Count:
    def __init__(self, name, all=False):
        """all: also say what is right"""
        self.name, self.all, self.n, self.bad = name, all, 0, 0

    def ok(self, good, what):
        self.n += 1
        self.bad += not good
        if self.all or not good:
            print("   right:" if good else "   WRONG:", what, flush=True)

    def end(self, more=""):
        """The last line of a test file: check_all.py reads it. Returns how many are wrong"""
        print(f"{self.name}: {self.n} checks, {self.n - self.bad} passed{more}")
        return self.bad
