"""Offline smoke tests: each day's agent.py runs end to end with a scripted model.

Run from the repo root:
    python -m unittest discover -s tests -v

These check the wiring each day teaches (the loop, retries, error messages,
the approval gate, the run limits). They don't measure how a real model
behaves; the READMEs do that with real runs.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scripted import answer, answer_in_blocks, call, forever, run_day  # noqa: E402

CHECKOUT = "checkout-service"
PAYMENT = "payment-service"


class Day1(unittest.TestCase):
    def test_calls_tools_then_answers(self):
        code, out, model = run_day(1, [
            call("get_service_health", service=CHECKOUT),
            call("search_logs", query="ERROR", service=CHECKOUT, min=10),
            answer("Root cause: payment-service is out of capacity."),
        ])
        self.assertEqual(code, 0, out)
        self.assertIn("tool call: get_service_health", out)
        self.assertIn("tool call: search_logs", out)
        self.assertIn("Root cause: payment-service is out of capacity.", out)
        health, logs = model.tool_results()
        self.assertIn("error_rate", health)  # the real tool ran on the fake registry
        self.assertIn(CHECKOUT, logs)  # and the real fixture log file

    def test_unknown_service_comes_back_as_text(self):
        code, out, model = run_day(1, [
            call("get_service_health", service="billing-service"),
            answer("No such service."),
        ])
        self.assertEqual(code, 0, out)
        self.assertIn("not found in services", model.tool_results()[0])


class Day2(unittest.TestCase):
    SEARCH = dict(query="ERROR", service=CHECKOUT, minutes=10)

    def test_transient_fault_is_retried_away(self):
        code, out, model = run_day(2, [call("search_logs", **self.SEARCH), answer("Found it.")],
                                   argv=["--fault", "transient"])
        self.assertEqual(code, 0, out)
        (result,) = model.tool_results()
        self.assertIn(CHECKOUT, result)  # two failures, then real log lines
        self.assertNotIn("unavailable", result)

    def test_permanent_fault_gets_an_honest_error(self):
        code, out, model = run_day(2, [call("search_logs", **self.SEARCH), answer("Logs are broken.")],
                                   argv=["--fault", "permanent"])
        self.assertEqual(code, 0, out)
        (result,) = model.tool_results()
        self.assertIn("will not work on retry", result)

    def test_naive_agent_stuck_in_a_loop_hits_the_step_cap(self):
        code, out, _ = run_day(2, forever("search_logs", **self.SEARCH),
                               argv=["--fault", "permanent", "--naive"])
        self.assertEqual(code, 1, out)
        self.assertIn("STOPPED", out)


class Day3(unittest.TestCase):
    def script(self):
        return [call("restart_service", service=PAYMENT), answer("Restarted payment-service.")]

    def test_approved_restart_runs(self):
        code, out, _ = run_day(3, self.script(), argv=["--auto", "approve"])
        self.assertEqual(code, 0, out)
        self.assertIn("APPROVAL NEEDED: restart_service", out)
        self.assertIn("Restarts executed: ['payment-service']", out)

    def test_rejected_restart_never_runs(self):
        code, out, _ = run_day(3, self.script(), argv=["--auto", "reject"])
        self.assertEqual(code, 0, out)
        self.assertIn("-> rejected", out)
        self.assertIn("Restarts executed: none", out)

    def test_no_gate_restarts_without_asking(self):
        code, out, _ = run_day(3, self.script(), argv=["--no-gate"])
        self.assertEqual(code, 0, out)
        self.assertNotIn("APPROVAL NEEDED", out)
        self.assertIn("Restarts executed: ['payment-service']", out)


class Day4(unittest.TestCase):
    def test_limits_allow_one_restart_and_end_a_runaway_run(self):
        code, out, model = run_day(4, forever("restart_service", service=PAYMENT), argv=["--auto", "approve"])
        self.assertEqual(code, 0, out)
        self.assertIn("Restarts executed: ['payment-service']", out)  # the second and later are refused
        self.assertIn("Model call limits exceeded", out)
        self.assertEqual(len(model.seen), 12)  # the model itself is called exactly 12 times
        self.assertIn("Model calls: 12 ", out)  # and the summary line says so (not 13)

    def test_without_limits_every_approved_restart_runs(self):
        script = [call("restart_service", service=PAYMENT) for _ in range(3)] + [answer("Done.")]
        code, out, _ = run_day(4, script, argv=["--auto", "approve", "--no-limits"])
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("APPROVAL NEEDED"), 3)
        self.assertIn("Restarts executed: ['payment-service', 'payment-service', 'payment-service']", out)
        self.assertIn("Model calls: 4 ", out)


class ListStyleAnswer(unittest.TestCase):
    def test_every_day_prints_the_text_of_a_block_answer(self):
        for day in (1, 2, 3, 4):
            with self.subTest(day=day):
                code, out, _ = run_day(day, [
                    call("get_service_health", service=PAYMENT),
                    answer_in_blocks("Root cause: ", "payment-service."),
                ])
                self.assertEqual(code, 0, out)
                self.assertIn("\nRoot cause: payment-service.\n", out)
                self.assertNotIn("annotations", out)  # the text, not the raw list


if __name__ == "__main__":
    unittest.main()
