from flask import session


def get_lang():
    return session.get('lang','en')
