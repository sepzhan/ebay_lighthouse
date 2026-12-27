FROM ociocorpcommsnpregistry.azurecr.io/baseimage/python:3.11.6-patch-20240611

WORKDIR /app

ADD ./requirements.txt /app

EXPOSE 8000

ADD . /app

RUN apt-get update && apt-get install -y libsasl2-dev python3-dev libldap2-dev libssl-dev

RUN pip install -i https://artifactory.corp.ebay.com/artifactory/api/pypi/PyPI/simple -r requirements.txt

RUN groupadd --gid 10000 jenkins \
  && useradd --uid 10000 --gid jenkins --shell /bin/bash --create-home jenkins \
  && chown -R 10000:10000 -R /app

ENV DJANGO_SETTINGS_MODULE=lighthouse.settings

CMD ["python3", "startup.py"]
