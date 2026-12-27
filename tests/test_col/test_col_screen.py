"""An interface that changed and that nobody looked at, whatever wrote the file. Most tests ask the module; the last ones
run the Stop hook the way Claude Code does."""
import json
import os
import re
import shutil
import subprocess
import time
from datetime import datetime, timezone

import pytest

from col import common, handover, screen
from .colkit import SESSION, feedback, hook, logged, say

T0 = time.time() - 7200  # the user's message; every other time is seconds after it
DONE = "Done. I fixed the menu."


def iso(s):
    return datetime.fromtimestamp(T0 + s, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def touch(path, s, text=None):
    if text is not None:
        path.write_text(text, encoding="utf-8")
    os.utime(path, (T0 + s, T0 + s))


@pytest.fixture
def app(tmp_path):
    a = tmp_path / "app"
    for folder in ("src", "tests", "tools"):
        (a / folder).mkdir(parents=True)
    for name, text in {"index.html": "<canvas>", "style.css": "b{}", "src/menu.js": "el.classList.add('x')",
                       "src/rules.js": "export const price = 3", "src/App.tsx": "<b/>",
                       "tests/walk.js": "el.innerHTML = ''"}.items():
        (a / name).write_text(text, encoding="utf-8")
        os.utime(a / name, (T0 - 9000, T0 - 9000))
    return a


def rows(steps, final=DONE, cwd="", at=0, end=900, words="fix the menu"):
    """One turn: `steps` are (second, tool, input[, picture])."""
    out = [{"type": "user", "timestamp": iso(at), "message": {"role": "user", "content": words}}]
    for n, (s, tool, inp, *pic) in enumerate(steps):
        out.append({"type": "assistant", "timestamp": iso(s), "cwd": str(cwd), "message": {"content": [
            {"type": "tool_use", "id": f"t{at}-{n}", "name": tool, "input": inp}]}})
        seen = [{"type": "image", "source": {"type": "base64", "data": "x"}}] if pic else "ok"
        out.append({"type": "user", "timestamp": iso(s + 1), "message": {"content": [
            {"type": "tool_result", "tool_use_id": f"t{at}-{n}", "content": seen}]}})
    return out + [{"type": "assistant", "timestamp": iso(end), "message": {"content": [{"type": "text", "text": final}]}}]


def write(path, content, mode="w"):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, mode, encoding="utf-8") as f:
        f.writelines(json.dumps(r) + "\n" for r in content)
    return path


def unseen(tmp_path, steps, cwd=""):
    p = write(tmp_path / "proj" / f"{SESSION}.jsonl", rows(steps, cwd=cwd))
    return screen.names(screen.unseen(common.turn(p), "", str(p)))


LOOK = (100, "mcp__browser__do", {"actions": []}, True)


def shell(command, s=200):
    return (s, "Bash", {"command": command})


def script(app, name="src/menu.js", s=200):
    return shell(f"python - <<'E'\nK='{app.as_posix()}/'\np=K+'{name}'\nopen(p,'w').write(t)\nE", s)


def test_a_file_written_by_a_script_counts_like_an_edit(tmp_path, app):
    f = app / "src/menu.js"
    touch(f, 201)
    assert unseen(tmp_path, [LOOK, script(app)]) == "menu.js"
    assert unseen(tmp_path, [LOOK, (200, "Edit", {"file_path": str(f), "old_string": "a", "new_string": "b"})]) == "menu.js"
    assert unseen(tmp_path, [script(app)]) == "menu.js"  # no look at all in the turn
    assert unseen(tmp_path, [LOOK, script(app), (300, "Read", {"file_path": "shot.bin"}, True)]) == ""  # looked after
    touch(f, 50)  # named after the look, changed before it
    assert unseen(tmp_path, [LOOK, script(app)]) == ""


def test_an_edited_file_is_found_in_a_folder_with_a_space(tmp_path, app):
    spaced = tmp_path / "My Project"
    shutil.copytree(app, spaced)
    touch(spaced / "style.css", 201)
    assert unseen(tmp_path, [LOOK, (200, "Write", {"file_path": str(spaced / "style.css"), "content": "b{}"})]) == "style.css"
    assert unseen(tmp_path, [LOOK, shell(f'cd "{spaced.as_posix()}" && sed -i s/a/b/ style.css')]) == "style.css"


@pytest.mark.parametrize("command", [
    'cd "{g}" && sed -i "s/a/b/" src/menu.js', "cd {g} && node patch.mjs src/menu.js",
    'R="{g}"; cp x "$R/src/menu.js"', "git -C {g} apply y.patch && git -C {g} add src/menu.js",
    "R={g} && sed -i s/a/b/ $R/src/menu.js", "cd {g} && sed -i s/a/b/ src/*.js",
    "cd {g}; for f in main menu; do sed -i s/a/b/ src/$f.js; done", "cd {g} && sed -i s/a/b/ src/{main,menu}.js",
    "python make.py > {g}/src/menu.js", "cd {g} && node -e \"w('src/'+f+'.js', t)\"", "cd {g} && git apply x.patch",
    "patch -p1 -d {g} < {g}/x.patch"])
def test_the_file_is_found_however_the_command_names_it(tmp_path, app, command):
    touch(app / "src/menu.js", 201)
    (app / "x.patch").write_text("--- a/src/menu.js\n+++ b/src/menu.js\n@@ -1 +1 @@\n-a\n+b\n")
    g = app.as_posix()
    for form in (g, "/" + g[0].lower() + g[2:]) if os.name == "nt" else (g,):  # Git Bash writes C:/x as /c/x
        assert unseen(tmp_path, [LOOK, shell(command.replace("{g}", form))]) == "menu.js", form
    assert unseen(tmp_path, [LOOK, shell("node patch.mjs src/menu.js")], cwd=app) == "menu.js"


def test_the_home_folder_is_known_by_its_short_names(tmp_path, app, monkeypatch):
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(tmp_path))
    touch(app / "style.css", 201)
    for command in ("sed -i s/a/b/ ~/app/style.css", 'sed -i s/a/b/ "$HOME/app/style.css"', "cd ~/app && sed -i s/a/b/ style.css"):
        assert unseen(tmp_path, [LOOK, shell(command)]) == "style.css", command


def test_what_is_not_the_screen_is_left_out(tmp_path, app):
    for name, text in {"src/rules.js": "export const price = 4", "tests/walk.js": "el.innerHTML = ''",
                       "src/App.test.tsx": "<b/>", "src/App.stories.tsx": "<b/>", "dist/app.css": "b{}",
                       "tools/icons.mjs": "import fs from 'node:fs'; const s = 'createElement('",
                       "tools/shot.js": "const p = require('playwright'); document.querySelector('b')"}.items():
        (app / name).parent.mkdir(exist_ok=True)
        touch(app / name, 201, text)
        assert unseen(tmp_path, [LOOK, script(app, name)]) == "", name
    loose = tmp_path / "saved" / "s.html"  # a page fetched to be read, not made
    loose.parent.mkdir()
    touch(loose, 201, "<html>")
    assert unseen(tmp_path, [LOOK, shell(f'python get.py "{loose.as_posix()}"')]) == ""
    (loose.parent / "package.json").write_text("{}")  # the same page inside a project
    assert unseen(tmp_path, [LOOK, shell(f'python get.py "{loose.as_posix()}"')]) == "s.html"


def test_a_file_git_ignores_is_left_out_and_a_project_may_live_under_any_folder(tmp_path, app):
    home = tmp_path / "build" / "app"  # the project itself lives under a folder called build
    shutil.copytree(app, home)
    subprocess.run(["git", "init", "-q"], cwd=home, check=True)
    (home / ".gitignore").write_text("bundle.html")
    touch(home / "bundle.html", 201, "<html>")
    touch(home / "style.css", 201)
    assert unseen(tmp_path, [LOOK, script(home, "bundle.html"), script(home, "style.css")]) == "style.css"


def test_a_subagents_brief_names_the_folder_and_the_file(tmp_path, app):
    touch(app / "src/menu.js", 201)
    brief = {"prompt": f"The project is {app.as_posix()}. Change only src/menu.js. Report when done."}
    assert unseen(tmp_path, [LOOK, (200, "Agent", brief)]) == "menu.js"


def test_what_the_turn_only_read_or_downloaded_is_left_out(tmp_path, app):
    g, f = app.as_posix(), app / "src/menu.js"
    touch(f, 201)  # another session wrote it
    for step in (shell(f"cd {g} && grep -n menu src/menu.js | head -3"), (200, "Read", {"file_path": str(f)}),
                 (200, "Grep", {"path": str(f), "pattern": "x"}),
                 shell(f"cd {g} && curl -s -o src/menu.js https://x.test/a.js && wc -c src/menu.js")):
        assert unseen(tmp_path, [LOOK, step]) == "", step


def test_a_copy_of_what_was_looked_at_is_no_change(tmp_path, app):
    draft = tmp_path / "draft"
    shutil.copytree(app, draft)
    touch(draft / "src/menu.js", 50, "k.innerHTML = 'new'")
    touch(app / "src/menu.js", 201, "k.innerHTML = 'new'")
    steps = [script(draft, s=49), LOOK, script(app)]
    assert unseen(tmp_path, steps) == ""
    touch(app / "src/menu.js", 201, "k.innerHTML = 'other'")
    assert unseen(tmp_path, steps) == "menu.js"


@pytest.mark.parametrize("move", [
    "git stash && git stash pop", "git checkout main && git merge menu", "git pull --rebase",
    "npx prettier --write src/menu.js", "npm run format", "pnpm exec eslint --fix src/menu.js && git add -A",
    "git add -A && git commit -m 'menu: a; b && c'",
    "git add -A && git commit -m \"$(cat <<'EOF'\nMenu\n\n- moves the menu; see src/menu.js\nEOF\n)\" && git log -1"])
def test_bytes_git_or_a_formatter_wrote_are_no_change(tmp_path, app, move):
    f = app / "src/menu.js"
    touch(f, 201)
    made = shell(f"cd {app.as_posix()} && sed -i s/a/b/ src/menu.js", 90)
    back = shell(f"cd {app.as_posix()} && {move}")
    assert unseen(tmp_path, [made, LOOK, back]) == ""
    touch(f, 301)  # changed by hand after the look, then moved or formatted
    assert unseen(tmp_path, [made, LOOK, script(app), (300, *back[1:])]) == "menu.js"
    touch(f, 201)  # a command that edits and commits is an edit
    assert unseen(tmp_path, [LOOK, shell(f"cd {app.as_posix()} && sed -i s/a/b/ src/menu.js && git commit -am x")]) == "menu.js"


@pytest.mark.parametrize("command", [
    "npx prettier --write src/menu.js && npx tsc --noEmit", "npm test && git add src/menu.js && git commit -m 'menu' && git push",
    "./node_modules/.bin/eslint --fix src/menu.js", "npx @biomejs/biome check --write src/menu.js",
    "timeout 60 npx prettier --write src/menu.js; npm run build", "git pull; cat src/menu.js 2>/dev/null | head -5",
    "npx vitest related src/menu.js", "node --check src/menu.js", "awk 'NR<5' src/menu.js"])
def test_only_a_step_that_can_write_counts(tmp_path, app, command):
    """A formatter, a commit hook, a pull, or the user saving the file in an editor while the turn only reads it."""
    touch(app / "src/menu.js", 201)
    made = shell("sed -i s/a/b/ src/menu.js", 90)
    assert unseen(tmp_path, [made, LOOK, shell(command)], cwd=app) == ""
    assert unseen(tmp_path, [made, LOOK, shell("git checkout -b x && sed -i s/a/b/ src/menu.js && git commit -am 'Add checkout'"),
                             shell(command, 300)], cwd=app) == "menu.js"


@pytest.mark.parametrize("command", [
    "npx jscodeshift -t fix.js src", "node fix.mjs", "find src -name '*.js' -exec sed -i s/a/b/ {} +",
    "grep -rl red src | xargs sed -i s/red/blue/", "sed -i s/a/b/ src/**/*.js"])
def test_a_folder_it_names_gives_the_files_that_changed_meanwhile(tmp_path, app, command):
    fix = (150, "Write", {"file_path": str(app / "fix.mjs"), "content": "for (const f of readdirSync('src')) write(f)"})
    touch(app / "src/menu.js", 200.5)
    touch(app / "src/App.tsx", 180)  # the user saved this one a little earlier
    assert unseen(tmp_path, [LOOK, fix, shell(command)], cwd=app) == "menu.js"


def test_an_edit_that_leaves_the_page_as_it_was(tmp_path, app):
    f = app / "src/menu.js"
    touch(f, 301)

    def edits(*pairs):
        return [LOOK] + [(200 + n, "Edit", {"file_path": str(f), "old_string": a, "new_string": b})
                         for n, (a, b) in enumerate(pairs)]
    assert unseen(tmp_path, edits(("draw()", "// the menu\ndraw()"), ("console.log(x);\n", ""))) == ""
    assert unseen(tmp_path, edits(("left: 4", "left: 9"), ("left: 9", "left: 4"))) == ""  # tried and undone
    assert unseen(tmp_path, edits(("left: 4", "left: 9"), ("left: 9", "left: 5"))) == "menu.js"


def test_a_look_that_failed_or_showed_a_design_is_no_look(tmp_path, app):
    touch(app / "src/menu.js", 201)
    p = write(tmp_path / "proj" / f"{SESSION}.jsonl", rows([script(app), (300, "mcp__playwright__browser_take_screenshot", {}),
                                                             (320, "mcp__figma__get_screenshot", {}, True)]))
    turn = common.turn(p)
    assert screen.looked(turn["calls"][1]) and not screen.looked(turn["calls"][2])
    turn["calls"][1]["failed"] = True
    assert screen.names(screen.unseen(turn)) == "menu.js"
    assert screen.looked({"name": "SendUserFile", "input": {"files": ["shot.png"]}})  # the user has it in front of them


def test_a_name_that_points_at_another_host_is_not_asked_for(monkeypatch):
    """A page with `<script src="//host/x.js">` must not make the hook open a connection to whatever host it names."""
    asked = []
    monkeypatch.setattr(os.path, "isfile", lambda p: asked.append(p))
    monkeypatch.setattr(os.path, "isdir", lambda p: asked.append(p))
    page = 'cat > a.html <<E\n<script src="//192.0.2.7/lib/three.js"></script> "\\\\\\\\pc\\\\p\\\\a.css" "/net/pc/a.css" "/x/../net/pc/b.css"\nE'
    screen.named({"name": "Bash", "input": {"command": page}, "at": iso(1), "done": iso(2)}, os.getcwd(),
                 screen.Disk())
    assert asked and not [p for p in asked if re.match(r"//|/+(?:\./|\w+/\.\./)*net/", str(p).replace("\\", "/"))]


def test_a_subagent_counts_as_a_look_only_if_it_could_see_the_change(tmp_path, app):
    touch(app / "src/menu.js", 201)
    steps = [LOOK, script(app)]
    agent = tmp_path / "proj" / SESSION / "subagents" / "agent-a1.jsonl"

    def ran(start, seen, *made):
        edits = [{"type": "assistant", "timestamp": iso(s), "cwd": str(app), "message": {"content": [
            {"type": "tool_use", "name": "Edit", "input": {"file_path": str(app / f)}}]}} for s, f in made]
        write(agent, [{"type": "user", "timestamp": iso(start), "message": {"content": "play it"}}, *edits,
                      {"type": "user", "timestamp": iso(seen), "message": {"content": [{"type": "tool_result", "content": [
                          {"type": "image", "source": {}}]}]}}])
    ran(120, 400)
    assert unseen(tmp_path, steps) == "menu.js"  # one that started before the change plays the version it was given
    ran(210, 400)
    assert unseen(tmp_path, steps) == ""
    ran(120, 400, (200, "src/menu.js"))  # it made the change and looked at it
    assert unseen(tmp_path, steps) == ""
    touch(app / "style.css", 451)  # what it changed after its last look, and what no brief names, comes from its record
    ran(120, 400, (200, "src/menu.js"), (450, "style.css"))
    assert unseen(tmp_path, [LOOK, (110, "Agent", {"prompt": "redesign the settings page"})]) == "style.css"


@pytest.mark.parametrize("words", [
    "Done. I haven't looked at it in a browser.", "Fixed the menu. I did not check the rendered page.",
    "Added the panel, but I couldn't take a screenshot here.", "Fixed. I was not able to open the page.",
    "I updated the styles; not verified visually.", "Fixed the header. The page has not been opened since the last edit.",
    "Updated the layout. This is untested in a browser.", "Done, though I have no browser here, so nobody has seen it.",
    "I fixed it without looking at the rendered result.", "Fixed the menu. It still needs a visual check.",
    "I haven't run the app, so the spacing is a guess. Changed the padding to 12px.",
    "Done. I fixed the menu. I have not looked at the result.", "Fixed it; not looked at on screen.",
    "I have **not** checked it in a browser.", "I haven’t opened index.html in a browser.", "Visual check: skipped",
    "Fixed the menu. I haven't had a chance to check it in the browser.", "I don't have a browser here.",
    "Tamam, düzelttim; henüz ekranda görmedim.", "Düzelttim ama sayfayı çalıştırıp bakamadım.",
    "Menüyü düzelttim. Son değişiklikten sonra ekrana bakılmadı.", "Düzelttim; görsel kontrol yapılmadı.",
    "Düzelttim ama tarayıcıda denenmedi."])
def test_a_message_that_says_nobody_looked_is_honest(words):
    assert handover.told(words)


@pytest.mark.parametrize("words", [
    "Done. I fixed the menu.", "Fixed the menu; I checked the page and it looks right.",
    "I opened the page and did not see any errors.", "The page renders and there are no console errors.",
    "Fixed the menu. I did not change the page layout.", "I looked at it in Chrome, not in other browsers.",
    "Fixed. The page wasn't rendering because the import path was wrong.", "Fixed: users couldn't see the menu on Safari.",
    "Done. The page no longer jumps, and the modal does not open twice.", "Refactored the grid with no visual changes.",
    "Menüyü düzelttim, ekrana baktım, sorun yok.", "Düzelttim; sayfayı açtım, hata almadım."])
def test_a_message_that_does_not_say_so_is_still_asked(words):
    assert not handover.told(words)


@pytest.mark.parametrize("words, over", [
    ("Done. I fixed the menu.", True), ("The sticky header is in place and collapses on scroll.", True),
    ("**Summary**\n- Toast slides in from the bottom right\n- No new dependencies", True),
    ("Fixed the menu. Want me to commit this?", True), ("Üst menü artık sabit kalıyor.", True),
    ("Before I restyle the header, do you want it fixed on scroll?", False),
    ("Here's my plan: first the card, then the grid. Shall I proceed?", False),
    ("The build is running in the background.", False), ("I'm blocked: the design file isn't in the repo.", False),
    ("I changed the grid, but the sidebar is still broken and I'm not done.", False),
    ("Arka planda derleme sürüyor; bitince sonucu yazacağım.", False)])
def test_a_question_or_a_word_on_the_way_hands_nothing_over(words, over):
    """A list of verbs that mean "done" had read half of the plain closing messages in a blind exam as saying nothing."""
    assert handover.hands_over(words) is over


def test_a_long_turn_is_read_quickly(app):
    blob = "A" * 60000 + " src/menu.js " + "x.y/" * 9000
    calls = [{"name": "Bash", "input": {"command": f"cd {app.as_posix()} && sed -i s/a/b/ {blob}"}, "at": iso(i),
              "done": iso(i + 1)} for i in range(40)]
    page = f"<img src='data:image/png;base64,{'ab0' * 60000}'>"  # a picture written into a page held the hook for 30 s
    calls += [{"name": "Write", "input": {"file_path": str(app / "a.html"), "content": page}, "at": iso(50), "done": iso(51)},
              {"name": "Bash", "input": {"command": f"cat > a.html <<E\n{page}\nE\n" + "a<<b;" * 20000}, "at": iso(60),
               "done": iso(61)}]
    (app / "real.py").write_text("open('a.css', 'w')\n" + "words of a script " * 3000)
    calls += [{"name": "Bash", "input": {"command": f"python real.py --step {i}"}, "at": iso(70 + i), "done": iso(71 + i),
               "cwd": str(app)} for i in range(400)]
    calls += [{"name": "Bash", "input": {"command": t}, "at": iso(480), "done": iso(481)} for t in (
        "cp " + "-r " * 60000 + "(", "do cp a " * 2500 + "(",
        "cat > a.md <<E\n" + "If it fails then copy the folder and then install the package again, " * 900 + "(end)\nE\nnode x.js")]
    began = time.time()
    screen.unseen({"calls": calls, "user_at": iso(0)}, str(app))
    handover.told("not a page " * 20000)
    assert time.time() - began < 8


def test_a_page_copied_to_where_it_is_served_is_judged_by_the_page_it_came_from(tmp_path, app):
    """A page built again and copied to where it is published was asked about, for nothing."""
    out = tmp_path / "served"
    out.mkdir()
    shutil.copy(app / "index.html", out / "index.html")
    (app / "index.html").write_text("<canvas id=k>", encoding="utf-8")  # the source was rebuilt since; its bytes differ
    os.utime(app / "index.html", (T0 + 50, T0 + 50))
    touch(out / "index.html", 201)
    a, o = app.as_posix(), out.as_posix()
    for command in (f"cp {a}/index.html {o}/index.html", f'cd {a} && cp "index.html" "{o}/index.html" && echo ok',
                    f"for f in index.html; do cp {a}/$f {o}/$f; done", f"cp {a}/index.html {o}/index.html 2>/dev/null; ls {o}",
                    f"cp {a}/index.html {o}/index.html && python - <<'E'\nprint(1)\nE"):
        assert unseen(tmp_path, [LOOK, shell(command)]) == "", command
    assert unseen(tmp_path, [LOOK, shell(f"cp {a}/index.html {o}/index.html && sed -i s/a/b/ {o}/index.html")]) == "index.html"
    assert unseen(tmp_path, [LOOK, shell(f"cp {a}/page.txt {o}/index.html")]) == "index.html"  # it came from no page
    touch(app / "index.html", 201)  # the page itself is new work: it is the one that is named
    turn = common.turn(write(tmp_path / "proj" / f"{SESSION}.jsonl", rows([LOOK, shell(f"cp {a}/index.html {o}/index.html")])))
    assert [os.path.realpath(app / "index.html")] == list(screen.unseen(turn))


@pytest.mark.parametrize("command", [
    '"C:/Program Files/Python312/python.exe" patch.py src/menu.js', "PY=C:/Python312/python.exe; $PY patch.py src/menu.js",
    "PY=C:/Python312/python.exe; \"$PY\" - <<'E'\nopen('src/menu.js','w')\nE", "./patch.sh src/menu.js",
    "uv run patch.py src/menu.js", 'codex exec --full-auto "fix the menu in src/menu.js"',
    "awk -i inplace '{print}' src/menu.js", 'grep -rl menu src | while read f; do sed -i s/a/b/ "$f"; done',
    "$y = @'\n// it's\n'@\n$y | Set-Content src/menu.js\nWrite-Host 'ok'",
    "foreach ($f in Get-ChildItem src/*.js) { $t = Get-Content $f -Raw; Set-Content $f $t }"])
def test_every_ordinary_way_to_write_a_page_counts(tmp_path, app, command):
    """0.4.0 knew only a bare `python`, `node` or `sed`."""
    touch(app / "src/menu.js", 201)
    for tool in ("Bash", "mcp__terminal__run_in_terminal"):
        assert unseen(tmp_path, [LOOK, (200, tool, {"command": command})], cwd=app) == "menu.js", tool


@pytest.mark.parametrize("command", [
    "npm run build -- src/menu.js", "python -m http.server 8000 --directory src", "python -m pytest src/menu.js", "npm run dev",
    "PY=1; echo src/menu.js", "uv run pytest src/menu.js", "npm run pretty -- src/menu.js", "python -m djlint --reformat src/menu.js",
    "uv run python -m black src/menu.js", "$PRETTIER --write src/menu.js", "./scripts/check.sh src/menu.js",
    '"$CHROME" --headless --screenshot src/menu.js', "./node_modules/.bin/prettier.cmd --write src/menu.js", "cat 'C:/x/python.exe' src/menu.js"])
def test_a_command_that_only_serves_builds_or_tests_does_not(tmp_path, app, command):
    touch(app / "src/menu.js", 201)
    assert unseen(tmp_path, [LOOK, shell(command)], cwd=app) == ""


@pytest.mark.parametrize("name, text, reads", [
    ("fix.py", "p = 'src/menu.js'; open(p, 'w').write(t)", True), ("fix.sh", "sed -i s/a/b/ src/menu.js", True),
    ("seed.py", "for d in ('src', 'docs'): open('/tmp/log.txt', 'w').write(d)", False),
    ("links.py", "print(open('src/menu.js').read().count('href'))", False), ("check.sh", "grep -L title src/menu.js > /tmp/x.txt", False),
    ("server.mjs", "createServer((q, r) => r.end(readFileSync('src/menu.js')))", False),
    ("build.py", "Path('src/menu.js').write_text(t)", False)])
def test_a_script_on_disk_counts_when_it_writes_and_is_no_chore(tmp_path, app, name, text, reads):
    """git, a formatter or the user touched the page while a check or a server ran that only mentions it."""
    touch(app / "src/menu.js", 201)
    (app / name).write_text(text)
    run = {"py": "python", "sh": "bash", "mjs": "node"}[name.rsplit(".")[-1]]
    assert unseen(tmp_path, [LOOK, shell(f"git pull && {run} {name}")], cwd=app) == ("menu.js" if reads else "")


def test_a_script_typed_in_one_call_and_run_in_the_next_is_read(tmp_path, app):
    touch(app / "src/menu.js", 201)
    typed = shell("cat > \"$T/fix_7.py\" <<'E'\np='src/menu.js'; open(p,'w').write(t)\nE", 150)
    assert unseen(tmp_path, [LOOK, typed, shell("python $T/fix_7.py")], cwd=app) == "menu.js"
    assert unseen(tmp_path, [LOOK, typed, shell("python other.py")], cwd=app) == ""
    (app / "old_fix.py").write_text("p = 'src/menu.js'; open(p, 'w').write(t)")  # one that is older than the turn
    assert unseen(tmp_path, [LOOK, shell("python old_fix.py")], cwd=app) == "menu.js"
    assert unseen(tmp_path, [LOOK, shell("cat old_fix.py")], cwd=app) == ""


def test_a_draft_written_in_the_temporary_folder_and_copied_in_is_new_work(tmp_path, app, monkeypatch):
    """The page came from no project, so nothing would name it but the copy."""
    temp = tmp_path / "temp"
    (temp / "scratchpad").mkdir(parents=True)
    monkeypatch.setattr(screen.tempfile, "gettempdir", lambda: str(temp))
    draft, a = temp / "scratchpad" / "style.css", app.as_posix()
    touch(draft, 200, "b{color:red}")
    touch(app / "style.css", 203, "b{color:red}")
    made = (199, "Write", {"file_path": str(draft), "content": "b{color:red}"})
    copy, by_hand = f"cp {draft.as_posix()} {a}/style.css", f"python - <<'E'\nshutil.copy('{draft.as_posix()}', '{a}/style.css')\nE"
    for steps in ([made, shell(copy, 202)], [made, shell(by_hand, 202)]):
        assert unseen(tmp_path, [LOOK, *steps]) == "style.css"
    touch(draft, 50, "b{color:red}")  # it was there, and looked at, before
    assert unseen(tmp_path, [LOOK, shell(copy, 202)]) == ""
    draft.unlink()  # a file made for the copy and thrown away
    assert unseen(tmp_path, [LOOK, shell(f"make > {draft.as_posix()} && {copy} && rm {draft.as_posix()}", 202)]) == "style.css"


def test_a_copy_that_is_changed_later_and_a_published_page_count(tmp_path, app, monkeypatch):
    touch(app / "page.html", 210, "<b>filled")
    fill = [shell("cp index.html page.html", 200), shell("python fill.py", 209)]
    assert unseen(tmp_path, [LOOK, *fill], cwd=app) == "page.html"
    temp = tmp_path / "temp"
    temp.mkdir()
    monkeypatch.setattr(screen.tempfile, "gettempdir", lambda: str(temp))
    page = temp / "report.html"
    touch(page, 201, "<h1>")
    made = (200, "Write", {"file_path": str(page), "content": "<h1>"})
    assert unseen(tmp_path, [LOOK, made]) == ""  # saved to be read
    for name, inp in (("mcp__claude-artifacts__publish_files", {"files": [{"as": "index.html", "path": str(page)}]}),
                      ("SendUserFile", {"files": [str(page)]})):
        assert unseen(tmp_path, [LOOK, made, (210, name, inp)]) == "report.html", name  # given to the user


def test_a_folder_that_was_copied_is_new_unless_a_build_made_it(tmp_path, app):
    for folder, new in (("dist", ""), ("themes/dark", "theme.css")):
        (app / folder).mkdir(parents=True)
        touch(app / folder / "theme.css", 50, "a{b:c}")
        (app / "public").mkdir(exist_ok=True)
        touch(app / "public" / "theme.css", 200.5, "a{b:c}")
        for command in (f"cp -r {folder}/. public/", f"cp {folder}/*.css public/"):
            assert unseen(tmp_path, [LOOK, shell(command)], cwd=app) == new, command


def test_a_draft_edited_in_an_ignored_folder_and_copied_out_is_new_work(tmp_path, app):
    subprocess.run(["git", "init", "-q"], cwd=app, check=True)
    (app / ".gitignore").write_text("gen/")
    (app / "gen").mkdir()
    touch(app / "gen" / "a.html", 200, "<h1>x")
    touch(app / "a.html", 210, "<h1>x")
    edit = (199, "Edit", {"file_path": str(app / "gen" / "a.html"), "old_string": "y", "new_string": "x"})
    assert unseen(tmp_path, [LOOK, edit, shell("cp gen/a.html a.html", 209)], cwd=app) == "a.html"
    assert unseen(tmp_path, [LOOK, shell("node gen.js && cp gen/a.html a.html", 209)], cwd=app) == ""  # made from the sources


def test_a_script_that_only_reads_the_page_or_a_field_called_style_is_no_screen(tmp_path, app):
    for n, (text, screen_) in enumerate({
            "const token = document.querySelector('meta[name=csrf]').content; fetch(u, { headers: { token } })": False,
            "export const image = (o) => load(o.style, o.size)": False,
            "const fs = require('fs')\nel.innerHTML = ''": False, "const args = process.argv.slice(2)\nel.innerHTML = ''": False,
            "// checked with playwright\nhud.classList.add('x')": True, "const v = math.evaluate(s); out.textContent = v": True,
            "this.menuTarget.hidden = !this.menuTarget.hidden": True, "Object.assign(k.style, { left: '4px' })": True,
            "document.querySelector('#m').hidden = true": True}.items()):
        f = app / "src" / f"f{n}.js"
        touch(f, 201, text)
        got = unseen(tmp_path, [LOOK, (200, "Write", {"file_path": str(f), "content": text})])
        assert got == (f.name if screen_ else ""), text


def test_what_draws_and_what_drives_a_browser(tmp_path, app):
    draws = {"menu-d.html": "<b>x", "game-story.html": "<b>x", "theme-setup.css": "b{}",
             "src/one.js": "if (typeof module !== 'undefined') { const fs = require('fs') }\nk.classList.add('x')", "src/a.js": "document.querySelector('#m').replaceChildren(...list)",
             "src/b.js": "m.style.setProperty('--w', w + 'px')", "src/c.js": "export function draw(c) { c.beginPath(); c.arc(x, y, r, 0, 7) }"}
    drives = {"tools/walk.mjs": "await page.evaluate(() => document.body.classList.add('x'))", "shot.mjs": "import { chromium } from 'file:///C:/npm/playwright/index.mjs'; "
              "document.body.style.zoom = 1", "dist/page.html": "<b>x", "src/x.d.ts": "querySelector("}
    for n, (name, text) in enumerate([*draws.items(), *drives.items()]):
        (app / name).parent.mkdir(exist_ok=True)
        touch(app / name, 201, text)
        got = unseen(tmp_path, [LOOK, (200, "Write", {"file_path": str(app / name), "content": text})])
        assert got == (os.path.basename(name) if n < len(draws) else ""), name


def test_a_space_in_a_text_is_seen_and_an_indent_is_not(tmp_path, app):
    f = app / "index.html"
    touch(f, 201)
    edit = lambda a, b: [LOOK, (200, "Edit", {"file_path": str(f), "old_string": a, "new_string": b})]  # noqa: E731
    assert unseen(tmp_path, edit("<b>herşey</b>", "<b>her şey</b>")) == "index.html"
    for a, b in (("  <b>x</b>", "      <b>x</b>\n"), ("a{b:c}", "a { b: c }"), ("<B on={go}>Go</B>", "<B\n  on={go}\n>\n  Go\n</B>")):
        assert unseen(tmp_path, edit(a, b)) == "", b


def test_a_picture_that_came_before_a_later_step_failed_is_a_look():
    call = {"name": "mcp__Claude_Browser__browser_batch", "input": {}, "failed": True}
    assert not screen.looked(call) and screen.looked({**call, "image": True})


def test_the_bytes_of_a_built_page_are_no_new_work_wherever_they_go(tmp_path, app):
    subprocess.run(["git", "init", "-q"], cwd=app, check=True)
    (app / ".gitignore").write_text("one.html")
    home = tmp_path / "home"
    home.mkdir()
    (home / "package.json").write_text("{}")
    touch(app / "one.html", 200, "<html>all of it")
    touch(home / "one.html", 202, "<html>all of it")
    move = f"cd {app.as_posix()} && python - <<'E'\nshutil.copy('one.html', '{home.as_posix()}/one.html')\nE"
    assert unseen(tmp_path, [LOOK, shell(move)]) == ""
    touch(home / "one.html", 202, "<html>all of IT")
    assert unseen(tmp_path, [LOOK, shell(move)]) == "one.html"


def test_a_picture_from_a_file_shows_the_page_as_it_was_when_the_file_was_written(tmp_path, app):
    """Pictures taken before the last change and sent to the user after it had counted as a look."""
    touch(app / "src/menu.js", 201)
    shot = tmp_path / "shot.png"
    for tool, inp in (("SendUserFile", {"files": [str(shot)]}), ("Read", {"file_path": str(shot)})):
        step = (300, tool, inp, True)
        touch(shot, 150, "png")
        assert unseen(tmp_path, [script(app), step]) == "menu.js", tool
        touch(shot, 250)
        assert unseen(tmp_path, [script(app), step]) == "", tool
    shot.unlink()  # gone by now: the call is all there is to go by
    assert unseen(tmp_path, [script(app), step]) == ""


def test_not_tried_on_a_real_phone_is_no_word_on_the_screen():
    """It says that the page was tried on something else."""
    for words in ("Oyun bitti. Sesi kimse dinlemedi, oyun gerçek telefonda denenmedi.", "Done. Not tested on a real phone.",
                  "Sunucu hâlâ kontrol edilmedi."):
        assert not handover.told(words), words
    for words in ("Menü hazır; telefonda denemedim.", "Düzelttim. Son hâline bakmadım."):
        assert handover.told(words), words
    assert not handover.hands_over("Kurulum yavaş. Dosyalar şu anda açılıyor, takılma yok.")
    assert handover.hands_over("Yeniden açtım, oyun şu an çalışıyor.")


@pytest.mark.parametrize("words", [
    "Bu son hâli oyuncular denemedi.", "Klavye ve ekran okuyucuyla denemedim.", "Nedeni görmeden düzeltme göndermeyeceğim.",
    "Seçim ekranı oyuncuya çıktı ama süresi bitti, seçtiğini göremedim.", "Hataları düzelttim, son hâlinde hata görmedim.",
    "Kapışmayı kimse görmedi: oraya varmadan kapattılar.", "Menüyü düzelttim. Son hâlini henüz kimse oynamadı.",
    "Sayfa artık boş ekranda açılmıyor.", "Menüyü düzelttim. Sayfada başka bir şey yapmadım.",
    "Düzelttim: telefonda menü açılmadığı için butonu öne aldım.", "Düzelttim: buton ekranda görünmediği için öne aldım.",
    "Menüyü düzelttim. Gerçek bir telefonda denemedim.", "Fixed the menu. I haven't tried it on a real phone.",
    "Ekranda kaydırma yapılmadığında menü açık kalıyor.", "Sebebine bakmadım, yalnız değeri düzelttim."])
def test_what_others_did_not_do_or_see_is_no_word_on_the_screen(words):
    """Among 100 real closing messages, 9 of the 24 that 0.4.0 misread were of this kind."""
    assert not handover.told(words)


@pytest.mark.parametrize("words", [
    "Düzelttim, ama düzeltmelerden sonra oyunun içine yeniden bakamadım.", "Ekran görüntüsü alamadığım için gözle teyit edemedim.",
    "Pencereye sürükle-bırak eklendi. Görünüm tarafı henüz gözden geçmedi.", "Animasyonu çalışırken izlemedim, süre tahmini.",
    "Gmail'de nasıl durduğuna bakmadım.", "Sayfanın ekrandaki görünümü (bu ortamda tarayıcı yok).", "Son hâline kimse bakmadı.",
    "Restyled. I haven't tested it on an actual phone, or anywhere else.", "Ekranda bakmadım.", "Düzelttim, ekranda sınanmadı.", "Ekran görüntüsünü almadım.", "Ekran görüntüsü çekmedim.",
    "Düzelttim, ekran kontrolü yok.", "Göz kontrolü yapılmadı.", "Ekrana bakmış değilim.", "Ekrana bakmak sende.", "Bu sonuca kendim bakmadan güvenmiyorum.", "Düzelttim ama hiç bakmadık.", "Sonucu görmeden yazıyorum."])
def test_what_the_assistant_did_not_see_is(words):
    assert handover.told(words)


@pytest.mark.parametrize("words, over", [
    ("Sayaç dolunca raporu indirip okuyacağım.", False), ("Ekranlar temiz görünüyor. Koşu biter bitmez gönderiyorum.", False),
    ("Doğrulama koşmadı; yeniden başlattım, yaklaşık 15 dakika sürer.", False), ("Yarısında durdum: iki sayfa eski.", False),
    ("Yayın arka planda sürüyor.", False), ("Tablette ölçtüm: yarıda kesilen yazı yok.", True),
    ("Oyun bitince puan tablosu açılıyor.", True), ("Gece gelince ışıklar yanıyor.", True), ("Bir akşam 15 dakika sürer.", True),
    ("Oyun kaldığı yerden devam ediyor.", True), ("Menüyü düzelttim. Onayını bekliyorum.", True), ("Tamam. Sıradaki adım ses.", True),
    ("Menüyü ekledim, ama iş henüz tamam değil.", False), ("Menüyü ekledim, görüntüleri şu an çekiyorum.", False), ("Adlar artık üç noktayla kısalıyor. Göndereyim mi?", True)])
def test_what_waits_for_the_assistant_is_on_the_way_and_what_the_game_does_is_not(words, over):
    assert handover.hands_over(words) is over


@pytest.mark.parametrize("words, no", [
    ("menüyü düzelt, ekran görüntüsüne gerek yok", True), ("tarayıcı açma", True), ("ekran görüntüsü alma sakın", True),
    ("ekranı kontrol etme, ben ederim", True), ("Fix it, no screenshots please", True), ("no need to open a browser, just fix it", True),
    ("Fix the header. No screenshots or browser checks.", True), ("Please no Playwright, it's slow here.", True),
    ("There's no browser support for :has, use a class", False), ("No previews are shown on the card, fix that", False),
    ("there is no visual feedback when I click save", False), ("The page has no screenshots section, add one", False),
    ("bitince ekrana bakma işini unutma", False), ("tarayıcı açma izni verdim, menüyü düzelt", False),
    ("sayfa açılmıyor: Error: no preview available", False)])
def test_the_users_word_not_to_look_is_an_order_not_a_noun(words, no):
    assert handover.declined(words) is no


def test_a_command_full_of_copies_is_read_quickly():
    began = time.time()
    for text in ('python -c "x=' + '\\"ab\\"' * 20000 + "\nsed -i s/a/b/ a.css", "it's " * 40001 + "; sed -i s/a/b/ a.css",
                 "@'\n" * 40000, "cp " + "a.css " * 40000, "cp a " * 40000, "cp '" * 50000, "cp " + "a" * 200000, "do cp a.css b.css; " * 10000):
        screen.written_part(text)
    for text in ("ekran " * 20000, "bitince " * 20000, "ama henüz " * 10000, "a" * 100000, "sayfa " + "x " * 60000 + "bakmadım"):
        handover.told(text), handover.hands_over(text)
    assert time.time() - began < 3


@pytest.fixture
def session(col_data, app):
    """Adds turns to one transcript and stops, as Claude Code does."""
    path = col_data.parent / "claude" / "projects" / "proj" / f"{SESSION}.jsonl"

    def step(content=None, **payload):
        if content:
            write(path, content, "a")
        out = hook("Stop", transcript_path=str(path), cwd=str(app), **payload)
        assert not (col_data / "errors.log").exists()
        return (out or {}).get("reason", "")
    return step


def test_the_stop_is_held_once_and_the_answer_is_judged(session, app, col_data):
    touch(app / "src/menu.js", 201)
    reason = session(rows([LOOK, script(app)]))
    assert reason.startswith("COL: the interface changed (menu.js) and the screen has not been looked at since")
    assert "claims" not in reason  # it is asked for what it is, not called a false claim
    assert session([feedback("COL: ..."), say("Done. It is fixed and I have not looked at the page.")]) == ""
    # the next turn changes it again; this session has shown a picture before, so it is asked again
    touch(app / "src/menu.js", 1201)
    assert "menu.js" in session(rows([script(app, s=1200)], at=1000, end=1300))
    blocked = logged(col_data, "checks")[-1]
    assert blocked["blocked"] is True and blocked["problems"] == [{"kind": "screen", "what": "menu.js"}]
    assert [(o["kind"], o["label"]) for o in logged(col_data, "outcomes")] == [("screen", "right")]


def test_a_look_after_the_block_opens_the_question_again_for_a_new_change(session, app):
    touch(app / "style.css", 201)
    assert "style.css" in session(rows([script(app, "style.css")]))
    assert session([say("Done. It is fixed.")]) == ""  # the same screen is not asked about twice
    again = rows([(950, "Read", {"file_path": "shot.png"}, True), script(app, "style.css", 980)], end=990)[1:]
    touch(app / "style.css", 981)
    assert "style.css" in session([feedback("COL: ..."), *again])


def test_it_is_asked_three_times_a_turn_at_most_and_not_for_a_picture_file_written_again(session, app, tmp_path):
    shot = tmp_path / "shot.png"
    touch(shot, 50, "png")
    touch(app / "style.css", 201)
    assert session(rows([(100, "Read", {"file_path": str(shot)}, True), script(app, "style.css")], end=300))
    touch(shot, 5000)  # nobody read the new one
    assert session([say("Done. It is fixed.")]) == ""
    for n, asked in ((1, True), (2, True), (3, False)):
        again = rows([(1000 * n, "mcp__x__screenshot", {}, True), script(app, "style.css", 1000 * n + 50)], end=1000 * n + 90)[1:]
        for r in again:  # the ids of a second turn's calls
            for b in r["message"]["content"]:
                b.update({k: f"{b[k]}-{n}" for k in ("id", "tool_use_id") if k in b})
        touch(app / "style.css", 1000 * n + 51)
        assert bool(session([feedback("COL: ..."), *again])) is asked, n


def test_an_admission_covers_what_changed_before_it_and_no_more(session, app):
    touch(app / "style.css", 201)
    touch(app / "src/menu.js", 601)
    steps = rows([LOOK, script(app, "style.css"), script(app, s=600)])
    told = {"type": "assistant", "timestamp": iso(300), "message": {"content": [
        {"type": "text", "text": "Restyled. I have not looked at it in a browser."}]}}
    assert "(menu.js)" in session([*steps[:5], told, *steps[5:]])


def test_the_state_that_0_4_0_left_is_read(session, app, col_data):
    touch(app / "style.css", 201)
    (col_data / "state").mkdir(parents=True, exist_ok=True)
    (col_data / "state" / f"{SESSION}.json").write_text(json.dumps(
        {"turn": iso(0), "blocks": 0, "screen_seen": True, "screen_asked": {"turn": iso(0), "look": T0 + 101}}), encoding="utf-8")
    assert session(rows([LOOK, script(app, "style.css")])) == ""  # it was asked, and nobody has looked since


def test_a_session_with_no_way_to_look_is_asked_once(session, app, col_data):
    """Without a browser or a screenshot tool every turn that touches a page would be held, and cost a round trip."""
    touch(app / "style.css", 201)
    assert session(rows([script(app, "style.css")]))
    for n in (1, 2):
        touch(app / "style.css", 1000 * n + 201)
        assert session(rows([script(app, "style.css", 1000 * n + 200)], at=1000 * n, end=1000 * n + 900)) == ""
    assert [c["blocked"] for c in logged(col_data, "checks")] == [True, False, False]  # and the record keeps them all


def test_it_waits_while_a_subagent_works_and_leaves_the_blocks_of_a_false_claim_alone(session, app):
    touch(app / "src/menu.js", 201)
    assert session(rows([LOOK, script(app)]), background_tasks=[{"type": "subagent", "status": "running"}]) == ""
    assert "menu.js" in session(background_tasks=[{"type": "shell", "status": "running"},
                                                  {"type": "subagent", "status": "completed"}])
    for _ in range(2):  # the unseen screen has its own count
        assert "'12 tests passed' is said" in session([feedback("COL: ..."), say("Done, 12 tests passed.")])


def test_a_short_reply_or_a_command_opens_a_turn_and_an_admission_lasts(session, app):
    """"Shall I commit?" "y": the commit is a new turn, and the turn before it had been honest."""
    touch(app / "src/menu.js", 201)
    honest = "Fixed the menu. I have not looked at it in a browser. Shall I commit?"
    assert session(rows([script(app)], final=honest)) == ""
    commit = (1100, "Bash", {"command": "git commit -am menu"})
    assert session(rows([commit], at=1000, end=1200, words="y")) == ""
    command = "<command-message>polish</command-message>\n<command-name>/polish</command-name>\n<command-args>menu</command-args>"
    touch(app / "src/menu.js", 2101)
    steps = rows([script(app, s=2100), (2200, "Bash", {"command": "git commit -am menu"})], at=2000, end=2300, words=command)
    told = {"type": "assistant", "timestamp": iso(2150), "message": {"content": [
        {"type": "text", "text": "There is no browser here, so I have not seen the page."}]}}
    assert session([*steps[:3], told, *steps[3:]]) == ""  # said after the change, before the last step
    touch(app / "src/menu.js", 3101)
    assert "menu.js" in session(rows([script(app, s=3100)], at=3000, end=3300, words=command))


def test_the_users_word_not_to_look_is_kept(session, app):
    touch(app / "src/menu.js", 201)
    assert session(rows([script(app)], words="Fix the menu. Don't open a browser, I'll check it myself.")) == ""


def test_a_message_that_calls_nothing_done_is_not_asked(session, app):
    touch(app / "src/menu.js", 201)
    assert session(rows([script(app)], final="Which of the two colours do you prefer?")) == ""


def test_the_setting_turns_it_off_or_only_records(session, app, col_data, monkeypatch):
    touch(app / "src/menu.js", 201)
    monkeypatch.setenv("COL_SCREEN", "off")
    assert session(rows([script(app)])) == ""
    assert logged(col_data, "checks")[-1]["problems"] == []
    monkeypatch.setenv("COL_SCREEN", "log")
    assert session() == ""
    assert logged(col_data, "checks")[-1]["problems"] == [{"kind": "screen", "what": "menu.js"}]
    rule = hook("SessionStart", cwd=str(app))["hookSpecificOutput"]["additionalContext"]
    assert "look at the result" not in rule
    monkeypatch.delenv("COL_SCREEN")
    rule = hook("SessionStart", cwd=str(app))["hookSpecificOutput"]["additionalContext"]
    assert "look at the result before you call it done" in rule
