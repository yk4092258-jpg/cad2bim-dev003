import re

s = open("data/sample_png2svg/005/reference.svg", encoding="utf-8").read()
pats = re.findall(r"<path[^>]*sink[^>]*>", s)
print("sink path tags:", len(pats))
for p in pats[:3]:
    print(p[:300])
    print("--")
i = s.find('data-semantic-name="sink"')
print("ctx:", s[i - 160 : i + 300].replace("\n", " "))
