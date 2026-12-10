"""Tests del módulo de estadísticas (SQLite en fichero temporal)."""

from stats import Stats


def test_record_interaction_cuenta_usuarios_unicos(tmp_path):
    s = Stats(tmp_path / "t.db")
    s.record_interaction(111)
    s.record_interaction(111)
    s.record_interaction(222)
    r = s.summary()
    assert r["users"] == 2
    assert r["interactions"] == 3
    s.close()


def test_record_member_change_cuenta_altas_y_bajas(tmp_path):
    s = Stats(tmp_path / "t.db")
    s.record_member_change(1, "Grupo A", "left", "member", 9)
    s.record_member_change(1, "Grupo A", "member", "administrator", 9)  # promoción, no alta
    s.record_member_change(1, "Grupo A", "administrator", "left", 9)
    s.record_member_change(2, "Grupo B", "left", "member", 10)
    r = s.summary()
    assert r["added"] == 2        # A (alta inicial) + B
    assert r["removed"] == 1      # A (baja)
    assert r["active_chats"] == 1  # solo B sigue activo
    s.close()


def test_estado_actual_del_chat_se_actualiza(tmp_path):
    s = Stats(tmp_path / "t.db")
    s.record_member_change(1, "G", "left", "member", 9)
    s.record_member_change(1, "G", "member", "kicked", 9)
    r = s.summary()
    assert r["active_chats"] == 0
    s.close()
