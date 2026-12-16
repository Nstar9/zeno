from utils.work_email import is_work_email, work_email_error


def test_accepts_company_email():
    assert is_work_email('analyst@acmefinance.com') is True
    assert work_email_error('analyst@acmefinance.com') is None


def test_rejects_gmail():
    assert is_work_email('user@gmail.com') is False
    assert 'work email' in work_email_error('user@gmail.com').lower()


def test_rejects_outlook():
    assert is_work_email('user@outlook.com') is False
