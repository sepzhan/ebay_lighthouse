# coding:utf-8
__author__ = 'cwang14'

from rest_framework import status
from rest_framework.exceptions import APIException


class UserNameInvalidateException(Exception):
    pass
