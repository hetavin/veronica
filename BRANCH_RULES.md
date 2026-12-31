# Branch rules of Veronica

Decided by the user on 2026-12-31. They count for the GitHub repo `hetavin/veronica`, for Windows and Mac together.
**Claude reads this file before every commit, push, merge or release.** The rules change only with the user's yes.

## The branches

| Branch | How long | What is in it |
|---|---|---|
| `main` | forever | Only finished, published versions |
| `development` | forever | All new work for Windows and Mac comes together here |
| `feature/<name>` | short | One new feature, for example `feature/smaller-mac-app` |
| `fix/<name>` | short | One bug, for example `fix/cancel-shutdown` |
| `release/<version>-build<number>` | short | A version that is being made ready, for example `release/0.1.0-build2`. Only last repairs |

There is no test branch. GitHub runs the tests by itself on every change, in every branch.

## The way of a change

`fix/...` or `feature/...` -> `development` -> `release/...` -> `main` -> GitHub release with all three installers

## The rules

1. Nobody works directly in `main` or `development`.
2. Nothing goes one step further while a test is failing, on Windows or on Mac.
3. All three installers (Windows, Mac Intel, Mac Apple) are built from the same version of the code and have the same version number.
4. A repair made in `release/...` also goes back into `development`.
5. A short branch is deleted when its work is in the next branch. Before that, check that nothing in it is missing there.
6. A version with a failed test or a failed build is never published.
7. Publishing always needs the user's yes, each time.

## Step by step

**A bug or a feature**
1. Make `fix/<name>` or `feature/<name>` from the newest `development`.
2. Change the code. Add a test that fails without the change.
3. Push. Wait until all tests on GitHub are green.
4. Join it into `development`, then delete the short branch.
5. A repaired bug is marked as repaired in `BUGS.md`.

**A release**
1. Make `release/<version>-build<number>` from `development`. Set the version and build number in `log.py`.
2. Only repairs from here on. Each one also goes back into `development`.
3. All tests green on Windows and Mac. Build all three installers from the same commit and compare their checksums.
4. Ask the user. After the yes: join into `main`, set the tag, publish the release.
5. Delete the release branch.

## Not done yet

- [ ] The Windows tests run on GitHub. Now only the Mac tests run there, and only for the branch `macos`
- [ ] Tests run on every branch, not only on `macos`
- [ ] `macos` is joined into `development`. Only when the Windows and Mac tests pass
- [ ] `main` exists. It is made when build 2 is ready, so it starts with a tested version
- [ ] GitHub itself protects `main` and `development`, so nobody can push there directly
- [ ] One workflow builds all three installers. Now the Windows installer is made on the user's PC with `make_installer.py`

Until `macos` is joined, the Mac work stays in the branch `macos`.
