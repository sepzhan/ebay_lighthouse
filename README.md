### setups environment
1. install python3.10 and virtualenv
2. create virtual environment by `virtualenv venv` and enable virtual environment by `source venv/bin/activate`
3. install development requirements `pip install -r dev_requirements.txt`
4. Please note that `pylint` is not included in the `dev_requirements.txt`. To use `pylint`, you need to install it separately: `pip install pylint`,`pip install pylint-django==2.5.2`
5. setup git hooks `pre-commit install`
6. install mypy types library, run `mypy ./`(you should config a local settings file first), and then run `mypy --install-types`
> notice: the name of virtual environment directory must be `venv`, otherwise git hooks won't work properly.

### load settings
set environment `DJANGO_SETTINGS_MODULE='lighthouse.xxx_settings'`  
`settings.py` will be loaded without `DJANGO_SETTINGS_MODULE` variable.  
`local_settings.py` will be ignored by git

### How to deploy
1. install docker
2. cd `{your-lighthouse-directory}`/
3. docker build -t lighthouse:`{your-image-tag}` .
4. docker run -p 8000:8000 lighthouse:`{your-image-tag}`

### API Documentation
after start up server try `http://localhost:8000/schema/swagger-ui/`

### Dev API Documentation
after start up server try `http://xxx/lighthouse/schema/swagger-ui/`

### pip install package from internal source
`pip install -i https://artifactory.corp.ebay.com/artifactory/api/pypi/PyPI/simple --no-cache-dir package_name_xxx==version`


### install openladp in Macos
`brew install openldap`

if there is mirror issue, redefine source:
- `export HOMEBREW_BREW_GIT_REMOTE="https://mirrors.tuna.tsinghua.edu.cn/git/homebrew/brew.git"`
- `export HOMEBREW_CORE_GIT_REMOTE="https://mirrors.tuna.tsinghua.edu.cn/git/homebrew/homebrew-core.git"`
- `export HOMEBREW_BOTTLE_DOMAIN="https://mirrors.tuna.tsinghua.edu.cn/homebrew-bottles"`
