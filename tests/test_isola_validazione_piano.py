"""Test unitari della validazione pura dei piani di Isola."""
import copy
import unittest

from isola_validazione_piano import (
    sanitize_judgement,
    sanitize_ripresa,
    sanitize_step,
    validate_plan,
)


class SanitizeStepTests(unittest.TestCase):
    def test_normalizes_text_intent_and_duration(self):
        step = sanitize_step({
            "testo": "  Mi   alzo  ",
            "intent": "MUOVI",
            "durata": 99,
            "oggetto": " sedia ",
            "luogo": " cucina ",
        })
        self.assertEqual(step, {
            "testo": "Mi alzo",
            "durata": 30.0,
            "intent": "muovi",
            "oggetto": "sedia",
            "luogo": "cucina",
        })

    def test_unknown_intent_becomes_altro(self):
        self.assertEqual(sanitize_step({
            "testo": "Azione", "intent": "teletrasporto"
        })["intent"], "altro")

    def test_empty_or_invalid_step_is_rejected(self):
        self.assertIsNone(sanitize_step(None))
        self.assertIsNone(sanitize_step({"testo": "   "}))


class ValidatePlanTests(unittest.TestCase):
    def test_non_action_is_a_conversation_result(self):
        self.assertEqual(validate_plan({"azione": False}), {"azione": False})

    def test_refusal_is_normalized_and_category_is_allowlisted(self):
        result = validate_plan({
            "azione": False,
            "rifiuto": " non_accettata ",
            "ragione": "Motivo",
            "categoria": "categoria inventata",
            "rivalutabile": False,
            "condizioni": [" una ", "", "due", "tre", "quattro"],
        })
        self.assertEqual(result, {
            "azione": False,
            "rifiuto": "non_accettata",
            "ragione": "Motivo",
            "categoria": "PRINCIPIO",
            "rivalutabile": False,
            "condizioni": ["una", "due", "tre"],
        })

    def test_plan_is_normalized_and_truncated(self):
        raw = {
            "azione": True,
            "obiettivo": "  Riordino   stanza ",
            "passi": [
                {"testo": "Primo", "intent": "prendi"},
                {"testo": "Secondo", "intent": "posa"},
                {"testo": "Terzo", "intent": "apri"},
            ],
        }
        original = copy.deepcopy(raw)
        result = validate_plan(raw, max_steps=2)
        self.assertEqual(len(result["passi"]), 2)
        self.assertEqual(result["obiettivo"], "Riordino stanza")
        self.assertFalse(result["condivisa"])
        self.assertEqual(raw, original)

    def test_action_without_valid_steps_is_rejected(self):
        self.assertIsNone(validate_plan({
            "azione": True, "passi": [{"testo": ""}]
        }))

    def test_obstacle_is_kept_only_at_valid_step_boundary(self):
        raw = {
            "azione": True,
            "passi": [{"testo": "Uno"}, {"testo": "Due"}],
            "imprevisto": {
                "dopo_passo": 1,
                "domanda": "La porta è chiusa?",
                "probabilita": 9,
                "passi_dopo": [{"testo": "Proseguo"}],
            },
        }
        result = validate_plan(raw)
        self.assertEqual(result["imprevisto"]["probabilita"], 0.6)
        self.assertEqual(result["imprevisto"]["dopo_passo"], 1)
        raw["imprevisto"]["dopo_passo"] = 2
        self.assertIsNone(validate_plan(raw)["imprevisto"])

    def test_invalid_root_is_rejected(self):
        self.assertIsNone(validate_plan(None))
        self.assertIsNone(validate_plan([]))


class OtherDecisionPayloadTests(unittest.TestCase):
    def test_judgement_accepts_only_supported_outcomes(self):
        self.assertEqual(
            sanitize_judgement({"esito": "RISOLTO", "nota": "Fatto"}),
            {"esito": "risolto", "nota": "Fatto"},
        )
        self.assertIsNone(sanitize_judgement({"esito": "forse"}))

    def test_resume_accepts_only_supported_outcomes(self):
        self.assertEqual(
            sanitize_ripresa({"esito": "RIPRENDI", "motivo": "Continuo"}),
            {"esito": "riprendi", "motivo": "Continuo"},
        )
        self.assertIsNone(sanitize_ripresa({"esito": "ignora"}))


if __name__ == "__main__":
    unittest.main()
