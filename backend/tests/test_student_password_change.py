import unittest
from unittest.mock import patch

from app.database import Database, hash_password, verify_password


class PasswordCursor:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, query, params=None):
        if query.startswith("UPDATE `user` SET password"):
            self.connection.password_hash = params[0]

    def fetchone(self):
        return {
            "id_user": 17,
            "password": self.connection.password_hash,
        }

    def close(self):
        pass


class PasswordConnection:
    def __init__(self, password):
        self.password_hash = hash_password(password)
        self.commits = 0

    def cursor(self, dictionary=False):
        return PasswordCursor(self)

    def commit(self):
        self.commits += 1

    def rollback(self):
        pass

    def close(self):
        pass


class StudentPasswordChangeTests(unittest.TestCase):
    def test_wrong_current_password_does_not_change_password(self):
        connection = PasswordConnection("old-password")
        database = Database()

        with patch.object(database, "_connect", return_value=connection):
            changed = database.change_student_password(
                "12345",
                "incorrect-password",
                "new-password",
            )

        self.assertFalse(changed)
        self.assertTrue(verify_password("old-password", connection.password_hash))
        self.assertEqual(connection.commits, 0)

    def test_valid_current_password_stores_new_password_hash(self):
        connection = PasswordConnection("old-password")
        database = Database()

        with patch.object(database, "_connect", return_value=connection):
            changed = database.change_student_password(
                "12345",
                "old-password",
                "new-password",
            )

        self.assertTrue(changed)
        self.assertTrue(verify_password("new-password", connection.password_hash))
        self.assertFalse(verify_password("old-password", connection.password_hash))
        self.assertEqual(connection.commits, 1)


if __name__ == "__main__":
    unittest.main()
