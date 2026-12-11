import { test } from "node:test";
import assert from "node:assert/strict";
import { customerCode, day, groupVnd, parseVnd, percentToRate, rateToPercent, stamp } from "../src/formats.ts";

test("Decimal rate is exact in both directions", () => {
  for (const [percentage, rate, display] of [
    ["0", "0", "0"], ["8", "0.08", "8"], ["12", "0.12", "12"],
    ["12,3456", "0.123456", "12,3456"], ["12.3456", "0.123456", "12,3456"],
    ["0,0001", "0.000001", "0,0001"], ["999999,9999", "9999.999999", "999999,9999"],
  ]) {
    assert.equal(percentToRate(percentage), rate);
    assert.equal(rateToPercent(rate), display);
  }
  assert.equal(rateToPercent("1E-6"), "0,0001");
  for (const wrong of ["", "-1", "1e2", "12,34567", "NaN", "12.1,2", "1 2", "1000000", " 12"]) {
    assert.throws(() => percentToRate(wrong));
  }
});

test("VND never drops invalid punctuation or unsafe digits", () => {
  assert.equal(groupVnd("5000000"), "5.000.000");
  assert.equal(parseVnd("5000000"), 5_000_000);
  assert.equal(parseVnd("5.000.000"), 5_000_000);
  assert.equal(parseVnd("9.007.199.254.740.991"), Number.MAX_SAFE_INTEGER);
  for (const wrong of ["", "0", "-10", "1e6", "5,5", "5.55", "5.000.00", "5000000₫", "9007199254740992"]) {
    assert.throws(() => parseVnd(wrong));
  }
});

test("timestamps use Vietnam time and date-only keeps the date", () => {
  assert.equal(stamp("2026-12-05T17:00:01Z"), "06/12/2026 00:00:01");
  assert.equal(stamp("2026-12-05T17:00:01.123456+00:00"), "06/12/2026 00:00:01");
  assert.equal(stamp("2026-12-05T03:02:01+07:00"), "05/12/2026 03:02:01");
  assert.equal(stamp("2026-02-30T00:00:00Z"), "—");
  assert.equal(stamp(null), "—");
  assert.equal(day("2026-12-05"), "05/12/2026");
  assert.equal(day("2026-02-29"), "—");
  assert.equal(day("2024-02-29"), "29/02/2024");
});

test("the customer prefix is stable and can collide", () => {
  assert.equal(customerCode("c3f0d457-0000-4000-8000-000000000000"), "KH-C3F0D457");
  assert.equal(customerCode("c3f0d457-0000-4000-8000-000000000001"), "KH-C3F0D457");
});
