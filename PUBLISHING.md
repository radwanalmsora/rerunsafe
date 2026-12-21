# Publishing to PyPI

1. Check that https://pypi.org/project/rerunsafe/ does not exist. If the name is
   taken, change `name` in `pyproject.toml`.
2. Create a GitHub repository called `rerunsafe` and upload **the contents** of
   this folder, including the hidden `.github` folder:

       git init
       git add .
       git commit -m "Release 0.1.0"
       git branch -M main
       git remote add origin https://github.com/YOUR_USERNAME/rerunsafe.git
       git push -u origin main

3. In GitHub: Settings > Environments > New environment > `pypi`.
4. On PyPI: https://pypi.org/manage/account/publishing/ (GitHub tab):

   | Field | Value |
   |---|---|
   | PyPI Project Name | rerunsafe |
   | Owner | YOUR_USERNAME |
   | Repository name | rerunsafe |
   | Workflow name | publish.yml |
   | Environment name | pypi |

5. Wait for the tests in the Actions tab to pass.
6. In GitHub: Releases > Draft a new release > tag `v0.1.0` > Publish release.

For later releases, raise the version in `pyproject.toml` and
`src/rerunsafe/__init__.py` first.
