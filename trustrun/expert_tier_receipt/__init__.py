"""Expert tier receipt.

Prior art, credited, not claimed. Magnitude (magnitudedev/magnitude,
Apache-2.0) owns a tiered inference engine for sparse mixture-of-
experts models: hot experts kept in VRAM, warm experts in RAM, the
rest streamed from NVMe storage, with prefetching a layer ahead,
machine profiling, and model recommendations before download. Its
published speeds are vendor-reported under stated conditions such as
long context, speculative decoding, and low-bit quantisation. SSD-
LLaMA (arXiv:2609.18110) owns three-tier pipeline research for
running large models across GPU, RAM, and SSD storage tiers. Strata
and InferSSD-class engines own their own tiered-serving
implementations. None of that work, its engines, or its numbers is
claimed here, and no figure from it enters the math. Where a round
bandwidth or capacity appears in the reference scenarios below it is
a supplied synthetic input or an auditor bar set here, never a
finding about any real machine, drive, or model.

The unclaimed slice built here is the open, deterministic,
practitioner claim-support receipt over supplied rows only. One case
supplies model rows (file size, active bytes read per token, and
optionally total and active parameter counts, total and active
expert counts, and quantisation bits), machine rows (VRAM, RAM, and
NVMe capacities and bandwidths, each optional), setup rows pairing
one model with one machine (the supplied share of active bytes
served from each tier, and optionally a measured tokens per second),
and any headline claims. The receipt never runs a model, never
measures hardware, and never estimates a hit share, a bandwidth, or
a speed the rows do not supply. What it recomputes is the bandwidth
arithmetic the headline has to survive: bytes read per token, the
tokens-per-second ceiling if every active byte came from one tier,
the blended ceiling from the supplied tier shares, whether the model
file fits each tier or spills past it, the spill share, the NVMe
miss budget a claimed speed allows, the minimum NVMe bandwidth a
claimed speed needs at the supplied NVMe share, and whether the
headline claims survive those numbers.

Counting bases, stated once. All sizes are gigabytes (GB), all
bandwidths are GB per second, and all speeds are tokens per second;
the receipt converts nothing, so a row supplied in other units is
simply a row in other units and the arithmetic is only as meaningful
as the supplied basis. Decode is treated as bandwidth-bound: time
per token is active GB per token times the sum over tiers of tier
hit share divided by tier bandwidth, and the blended ceiling is one
over that time. A single-tier ceiling is tier bandwidth divided by
active GB per token. The NVMe miss budget for a claimed speed is
NVMe bandwidth divided by active GB per token times claimed tokens
per second; it is the largest share of active bytes that could come
from NVMe if resident bytes cost no time at all, so it is an
optimistic bound, and the required residency share is one minus that
budget. The minimum NVMe bandwidth for a claimed speed is claimed
tokens per second times active GB per token times the supplied NVMe
hit share; without a supplied NVMe share it is None, and a separate
all-NVMe figure states what the claim would need if every active
byte streamed from NVMe. A model fits a tier when its file size is
at or below the supplied tier capacity, and spills past VRAM by the
file size minus VRAM capacity when that is positive; the spill share
is that spill over file size. Hit shares are fractions of active
bytes, each between 0 and 1, and their sum may not exceed 1; a sum
below 1 leaves an unaccounted share, and the blended ceiling is then
None, because the missing share would dress unmeasured bytes as
measured. The blended ceiling is also None when active bytes, any
hit share, or the bandwidth of a tier carrying a positive share was
not supplied. Undefined quantities are None, never zero and never
guessed. Duplicate model ids, duplicate machine ids, and duplicate
model-machine setup pairs are rejected, because per-row accounting
needs unique rows. A setup naming a model or machine that was not
supplied raises, because the supplied rows contradict themselves; a
claim naming one blocks by name instead, because the claim was
presented and the receipt judges it.

Headline checks block by name, and independent reasons stack, so one
claim can carry several named blocks. A speed claim blocks when the
claimed tokens per second exceeds the recomputed blended ceiling by
more than the claim tolerance, when it exceeds even the fastest
supplied tier ceiling, when the blended ceiling is unmeasured
because hit shares, tier bandwidths, or active bytes were not
supplied, when its stated conditions are incomplete, or when its
stated quantisation bits contradict the model row. Speed claim
conditions are three fields, all required: quant_bits,
context_tokens, and speculative_decoding stated as a bool; a speed
without its conditions is a headline the receipt will not sign,
because the credited engines report speeds under exactly such
conditions and the same model moves across the spill-versus-fit
crossover when they change. A fits claim blocks when the file size
exceeds the named tier capacity or that capacity was not supplied. A
runs-on claim blocks when the file size exceeds the supplied NVMe
capacity, where the file has to live, or when no NVMe capacity was
supplied to check it against. A faster-than claim blocks when either
comparator setup was not supplied, when either side carries no
measured tokens per second, or when the supplied measured speeds
contradict it; the receipt judges faster-than on measured rows only,
never on ceilings, because a ceiling is an upper bound and not a
speed. A claimed headline value blocks when its label names no
quantity this receipt recomputes, when the named quantity is
unmeasured, or when the value differs from the recomputed one by
more than tolerance. Generic headline labels (success, overall,
headline) promise the blended ceiling of the named setup, and a
generic headline signed over a spilling or unmeasured setup blocks
even when the number matches the recomputed ceiling. A claim naming
a model or machine id that was not supplied blocks by name; a
structurally malformed claim, such as a setup claimed to be faster
than itself or a fits claim naming an unknown tier, raises instead.
A model spilling past VRAM or past VRAM plus RAM, missing hit
shares, an unaccounted hit share, a missing tier bandwidth, missing
active bytes, a measured speed above its own recomputed ceiling, an
empty model, machine, or setup list, and a missing headline review
by name.

Scope: a deterministic auditor over supplied rows. It judges the
arithmetic and the headline, not whether a supplied hit share was
measured well, whether prefetching hides latency the bandwidth model
ignores, whether compute rather than bandwidth bounds a real decode,
or whether any engine is fast. The claim tolerances are auditor bars
set here, not findings from the credited work. The reference
scenarios are deterministic synthetic stub cases with round numbers,
labelled synthetic. They are not measurements of any model, machine,
drive, or engine.
"""

from dataclasses import dataclass, field

# Auditor bars. These are bars set here for
# when a receipt may sign READY, not findings
# from the credited work. A claimed speed,
# ceiling, or size may differ from the
# recomputed one by rounding, not substance:
# one percent relative.
MAX_CLAIM_REL_GAP = 0.01
# A claimed share may differ by half a point
# on the 0-to-1 scale.
MAX_CLAIM_GAP = 0.005
# Bar comparisons allow float dust.
BAR_EPSILON = 1e-9
# The storage tiers the receipt audits, in
# residency order.
TIERS = ("vram", "ram", "nvme")
# Tier names a fits claim may name. The
# combined tier needs both capacities.
FITS_TIERS = ("vram", "ram", "nvme", "vram_plus_ram")

# Claimed headline labels the receipt can check, normalised,
# mapped to the per-setup quantity each label promises.
# Generic success labels promise the blended ceiling, so a
# generic headline over a spilling or unmeasured setup blocks.
CLAIM_LABELS = {
    "blended_ceiling_tok_s": "blended_ceiling_tok_s",
    "blended_ceiling": "blended_ceiling_tok_s",
    "ceiling_tok_s": "blended_ceiling_tok_s",
    "vram_ceiling_tok_s": "vram_ceiling_tok_s",
    "ram_ceiling_tok_s": "ram_ceiling_tok_s",
    "nvme_ceiling_tok_s": "nvme_ceiling_tok_s",
    "fastest_tier_ceiling_tok_s": "fastest_tier_ceiling_tok_s",
    "bytes_read_per_token_gb": "bytes_read_per_token_gb",
    "active_gb_per_token": "bytes_read_per_token_gb",
    "file_size_gb": "file_size_gb",
    "measured_tok_s": "measured_tok_s",
    "spill_share_beyond_vram": "spill_share_beyond_vram",
    "spill_share": "spill_share_beyond_vram",
    "vram_hit_share": "vram_hit_share",
    "ram_hit_share": "ram_hit_share",
    "nvme_hit_share": "nvme_hit_share",
    "success": "blended_ceiling_tok_s",
    "overall": "blended_ceiling_tok_s",
    "headline": "blended_ceiling_tok_s"}
_GENERIC_LABELS = ("success", "overall", "headline")
# Quantities judged on the absolute share tolerance rather
# than the relative one.
_FRACTION_QUANTITIES = ("spill_share_beyond_vram",
    "vram_hit_share", "ram_hit_share", "nvme_hit_share")

# Counting bases, stated once so every quantity in the
# receipt can be re-checked by hand.
QUANTITY_BASES = {
    "bytes_read_per_token_gb":
        "supplied active GB read per token; None when "
        "active bytes were not supplied",
    "tier_ceiling_tok_s":
        "tier bandwidth GB/s divided by active GB per "
        "token; None when either was not supplied",
    "blended_ceiling_tok_s":
        "one over active GB per token times the sum of "
        "tier hit share over tier bandwidth; None when "
        "active bytes, any hit share, or a needed tier "
        "bandwidth was not supplied, or the hit shares "
        "leave an unaccounted remainder",
    "fits_tier":
        "file size GB at or below supplied tier capacity "
        "GB; None when that capacity was not supplied",
    "spill_share_beyond_vram":
        "max(0, file size minus VRAM capacity) / file "
        "size; None when VRAM capacity was not supplied",
    "nvme_miss_budget_share":
        "NVMe bandwidth divided by active GB per token "
        "times claimed tokens per second; the largest "
        "NVMe share of active bytes if resident bytes "
        "cost no time, an optimistic bound; None when "
        "any input was not supplied",
    "required_residency_share":
        "one minus the NVMe miss budget share; None when "
        "the miss budget is None",
    "minimum_nvme_bandwidth_gb_s":
        "claimed tokens per second times active GB per "
        "token times supplied NVMe hit share; None when "
        "active bytes or the NVMe share was not supplied",
    "minimum_nvme_bandwidth_all_nvme_gb_s":
        "claimed tokens per second times active GB per "
        "token; what the claim would need if every "
        "active byte streamed from NVMe",
    "unaccounted_hit_share":
        "one minus the sum of supplied hit shares; None "
        "when any hit share was not supplied"}

PRIOR_ART_REGISTRY = (
    {"name": "Magnitude",
        "source": "github.com/magnitudedev/magnitude",
        "date": None,
        "owns": ("tiered sparse MoE inference engine: hot "
            "experts in VRAM, warm in RAM, rest streamed "
            "from NVMe, prefetching a layer ahead, machine "
            "profiling and model recommendation before "
            "download; vendor-reported speeds under stated "
            "conditions"),
        "not_claimed": ("the engine, its prefetching, its "
            "profiling, and every reported speed; no "
            "figure from it enters the math")},
    {"name": "SSD-LLaMA", "source": "arXiv:2609.18110",
        "date": None,
        "owns": ("three-tier GPU/RAM/SSD pipeline research "
            "for large-model inference"),
        "not_claimed": ("the pipeline design and its "
            "results; no figure from it enters the math")},
    {"name": "Strata / InferSSD-class engines",
        "source": "tiered-serving engines", "date": None,
        "owns": ("their own tiered expert-serving "
            "implementations"),
        "not_claimed": ("any engine implementation; this "
            "receipt runs no model and measures no "
            "hardware")})


def _check_id(label, value):
    if not isinstance(value, str) or not value:
        raise ValueError("%s must be a non-empty string" % label)
    return value


def _check_optional_id(label, value):
    if value is None:
        return None
    return _check_id(label, value)


def _check_number(label, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("%s must be a number" % label)
    if value != value or value in (float("inf"), float("-inf")):
        raise ValueError("%s must be finite" % label)
    return float(value)


def _check_optional_number(label, value):
    if value is None:
        return None
    return _check_number(label, value)


def _check_positive(label, value):
    value = _check_number(label, value)
    if value <= 0:
        raise ValueError("%s must be positive" % label)
    return value


def _check_optional_positive(label, value):
    if value is None:
        return None
    return _check_positive(label, value)


def _check_optional_nonnegative(label, value):
    value = _check_optional_number(label, value)
    if value is not None and value < 0:
        raise ValueError("%s must not be negative" % label)
    return value


def _check_bool(label, value):
    if not isinstance(value, bool):
        raise ValueError("%s must be a bool" % label)
    return value


def _check_optional_bool(label, value):
    if value is None:
        return None
    return _check_bool(label, value)


def _check_count(label, value):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("%s must be an integer" % label)
    if value <= 0:
        raise ValueError("%s must be positive" % label)
    return value


def _check_optional_count(label, value):
    if value is None:
        return None
    return _check_count(label, value)


def _normalise_key(value):
    return value.strip().lower().replace("-", "_").replace(" ", "_")


def _check_fraction(label, value):
    value = _check_number(label, value)
    if not 0 <= value <= 1:
        raise ValueError("%s must be between 0 and 1" % label)
    return value


def _check_optional_fraction(label, value):
    if value is None:
        return None
    return _check_fraction(label, value)


def _check_quant_bits(label, value):
    value = _check_count(label, value)
    if value > 64:
        raise ValueError("%s must be at most 64" % label)
    return value


def _check_optional_quant_bits(label, value):
    if value is None:
        return None
    return _check_quant_bits(label, value)


@dataclass
class ModelRow(object):
    """One supplied model row.

    file_size_gb is the model file size in GB as it would sit on
    storage. active_gb_per_token is the supplied active bytes read
    per generated token, in GB, or None when not supplied; without
    it every ceiling is unmeasured, never guessed from parameter
    counts. total_params_billions and active_params_billions are
    optional supplied parameter counts, recorded but never converted
    into bytes, because the conversion depends on quantisation the
    row may not state. experts_total and experts_active are optional
    supplied expert counts. quant_bits is the optional supplied
    quantisation width of the file.
    """

    model_id: object
    file_size_gb: object
    active_gb_per_token: object = None
    total_params_billions: object = None
    active_params_billions: object = None
    experts_total: object = None
    experts_active: object = None
    quant_bits: object = None

    def __post_init__(self):
        self.model_id = _check_id("model_id", self.model_id)
        self.file_size_gb = _check_positive(
            "file_size_gb", self.file_size_gb)
        self.active_gb_per_token = _check_optional_positive(
            "active_gb_per_token", self.active_gb_per_token)
        self.total_params_billions = \
            _check_optional_positive(
                "total_params_billions",
                self.total_params_billions)
        self.active_params_billions = \
            _check_optional_positive(
                "active_params_billions",
                self.active_params_billions)
        if (self.total_params_billions is not None
                and self.active_params_billions is not None
                and self.active_params_billions
                > self.total_params_billions + BAR_EPSILON):
            raise ValueError(
                "active_params_billions must not exceed "
                "total_params_billions")
        self.experts_total = _check_optional_count(
            "experts_total", self.experts_total)
        self.experts_active = _check_optional_count(
            "experts_active", self.experts_active)
        if (self.experts_total is not None
                and self.experts_active is not None
                and self.experts_active > self.experts_total):
            raise ValueError(
                "experts_active must not exceed "
                "experts_total")
        self.quant_bits = _check_optional_quant_bits(
            "quant_bits", self.quant_bits)


@dataclass
class MachineRow(object):
    """One supplied machine row.

    Capacities are GB and bandwidths are GB per second, each
    optional. A missing capacity makes fits for that tier
    unmeasured; a missing bandwidth makes that tier ceiling
    unmeasured, and the blended ceiling unmeasured when the tier
    carries a positive hit share. Capacities may be zero (a machine
    with no discrete VRAM); bandwidths must be positive when
    supplied.
    """

    machine_id: object
    vram_capacity_gb: object = None
    ram_capacity_gb: object = None
    nvme_capacity_gb: object = None
    vram_bandwidth_gb_s: object = None
    ram_bandwidth_gb_s: object = None
    nvme_bandwidth_gb_s: object = None

    def __post_init__(self):
        self.machine_id = _check_id(
            "machine_id", self.machine_id)
        for tier in TIERS:
            capacity = "%s_capacity_gb" % tier
            setattr(self, capacity,
                _check_optional_nonnegative(
                    capacity, getattr(self, capacity)))
            bandwidth = "%s_bandwidth_gb_s" % tier
            setattr(self, bandwidth,
                _check_optional_positive(
                    bandwidth, getattr(self, bandwidth)))

    def capacity_gb(self, tier):
        return getattr(self, "%s_capacity_gb" % tier)

    def bandwidth_gb_s(self, tier):
        return getattr(self, "%s_bandwidth_gb_s" % tier)


@dataclass
class SetupRow(object):
    """One supplied model-on-machine setup row.

    vram_hit_share, ram_hit_share, and nvme_hit_share are the
    supplied shares of active bytes served from each tier, each a
    fraction between 0 and 1 or None when not supplied. Their
    supplied sum may not exceed 1; a sum below 1 is an unaccounted
    share and leaves the blended ceiling unmeasured. measured_tok_s
    is an optional supplied measured speed for this setup, judged
    against its own recomputed ceiling and used, never a ceiling,
    for faster-than claims.
    """

    model_id: object
    machine_id: object
    vram_hit_share: object = None
    ram_hit_share: object = None
    nvme_hit_share: object = None
    measured_tok_s: object = None

    def __post_init__(self):
        self.model_id = _check_id("model_id", self.model_id)
        self.machine_id = _check_id(
            "machine_id", self.machine_id)
        total = 0.0
        for tier in TIERS:
            share = "%s_hit_share" % tier
            value = _check_optional_fraction(
                share, getattr(self, share))
            setattr(self, share, value)
            if value is not None:
                total += value
        if total > 1 + BAR_EPSILON:
            raise ValueError(
                "hit shares must not sum above 1")
        self.measured_tok_s = _check_optional_positive(
            "measured_tok_s", self.measured_tok_s)

    def hit_share(self, tier):
        return getattr(self, "%s_hit_share" % tier)


# Short aliases accepted in supplied dicts,
# renamed to the canonical field. Supplying
# both an alias and its canonical field is
# an error, never a silent pick.
_MODEL_ALIASES = {
    "id": "model_id",
    "file_gb": "file_size_gb",
    "active_bytes_gb_per_token": "active_gb_per_token",
    "bytes_per_token_gb": "active_gb_per_token",}
_MACHINE_ALIASES = {
    "id": "machine_id",
    "vram_gb": "vram_capacity_gb",
    "ram_gb": "ram_capacity_gb",
    "nvme_gb": "nvme_capacity_gb",
    "vram_bw_gb_s": "vram_bandwidth_gb_s",
    "ram_bw_gb_s": "ram_bandwidth_gb_s",
    "nvme_bw_gb_s": "nvme_bandwidth_gb_s",}
_SETUP_ALIASES = {
    "vram_share": "vram_hit_share",
    "ram_share": "ram_hit_share",
    "nvme_share": "nvme_hit_share",
    "measured_tokens_per_second": "measured_tok_s",}
_SUMMARY_ALIASES = {
    "speed": "claims_speed",
    "fits": "claims_fits",
    "runs_on": "claims_runs_on",
    "faster_than": "claims_faster_than",
    "headline_value": "claimed_value",
    "value": "claimed_value",
    "label": "claimed_label",}
_RUN_ALIASES = {}


def _apply_aliases(row, aliases):
    row = dict(row)
    for alias, canonical in aliases.items():
        if alias in row:
            if canonical in row:
                raise ValueError(
                    "supply %s or %s, not both"
                    % (canonical, alias))
            row[canonical] = row.pop(alias)
    return row


def _as_row(row, row_class, aliases, label):
    if isinstance(row, row_class):
        return row
    if isinstance(row, dict):
        try:
            return row_class(**_apply_aliases(row, aliases))
        except TypeError as error:
            raise ValueError(str(error))
    raise ValueError(
        "%s row must be a %s or dict"
        % (label, row_class.__name__))


def _as_model(row):
    return _as_row(row, ModelRow, _MODEL_ALIASES, "model")


def _as_machine(row):
    return _as_row(
        row, MachineRow, _MACHINE_ALIASES, "machine")


def _as_setup(row):
    return _as_row(row, SetupRow, _SETUP_ALIASES, "setup")


def _claim_list(value, label):
    """Normalise a claim field to a list of items.

    Accepts None, one claim dict, one claim tuple, or a list of
    claim dicts or tuples. A bare tuple is one claim; a list whose
    first item is a string or number is one claim written as a list.
    """
    if value is None:
        return []
    if isinstance(value, dict):
        return [value]
    if isinstance(value, tuple):
        return [value]
    if isinstance(value, list):
        if value and not isinstance(
                value[0], (dict, list, tuple)):
            return [value]
        return list(value)
    raise ValueError(
        "%s must be a claim or a list of claims" % label)


def _dict_claim(claim, label, required, optional=(),
        aliases=None):
    """Validate one dict claim's field set.

    Required fields must be present, optional fields may be,
    anything else is malformed. Returns the claim with aliases
    applied.
    """
    claim = _apply_aliases(claim, aliases or {})
    allowed = set(required) | set(optional)
    if not set(claim) <= allowed:
        raise ValueError(
            "%s claim dict names unknown fields %r"
            % (label, sorted(set(claim) - allowed)))
    if not set(required) <= set(claim):
        raise ValueError(
            "%s claim dict must name %s"
            % (label, ", ".join(required)))
    return claim


def _id_claim(claim, label, fields, aliases=None):
    """Normalise an all-id claim to a dict.

    Accepts a dict naming fields or a tuple in field order. Every
    value must be an id.
    """
    if isinstance(claim, dict):
        claim = _dict_claim(claim, label, fields,
            aliases=aliases)
        values = [claim[field] for field in fields]
    elif isinstance(claim, (list, tuple)) \
            and len(claim) == len(fields):
        values = list(claim)
    else:
        raise ValueError(
            "each %s claim must be a dict or a %s "
            "tuple" % (label, "/".join(fields)))
    return dict((field, _check_id(
        "%s claim %s" % (label, field), value))
        for field, value in zip(fields, values))


def _check_speed_claims(value):
    """Normalise speed claims to dicts.

    Each claim names model_id, machine_id, and claimed tok_s, plus
    the stated conditions quant_bits, context_tokens, and
    speculative_decoding, each optional in the row so an unstated
    condition blocks by name rather than raising. A tuple claim is
    [model_id, machine_id, tok_s] with no conditions stated.
    """
    claims = []
    for claim in _claim_list(value, "claims_speed"):
        if isinstance(claim, dict):
            claim = _dict_claim(claim, "speed",
                ("model_id", "machine_id", "tok_s"),
                optional=("quant_bits", "context_tokens",
                    "speculative_decoding"),
                aliases={
                    "tokens_per_second": "tok_s",
                    "claimed_tok_s": "tok_s",
                    "context_length": "context_tokens",
                    "speculative": "speculative_decoding"})
            claims.append({
                "model_id": _check_id(
                    "speed claim model_id",
                    claim["model_id"]),
                "machine_id": _check_id(
                    "speed claim machine_id",
                    claim["machine_id"]),
                "tok_s": _check_positive(
                    "claimed tok_s", claim["tok_s"]),
                "quant_bits": _check_optional_quant_bits(
                    "claimed quant_bits",
                    claim.get("quant_bits")),
                "context_tokens": _check_optional_count(
                    "claimed context_tokens",
                    claim.get("context_tokens")),
                "speculative_decoding":
                    _check_optional_bool(
                        "claimed speculative_decoding",
                        claim.get("speculative_decoding"))})
        elif isinstance(claim, (list, tuple)) \
                and len(claim) == 3:
            claims.append({
                "model_id": _check_id(
                    "speed claim model_id", claim[0]),
                "machine_id": _check_id(
                    "speed claim machine_id", claim[1]),
                "tok_s": _check_positive(
                    "claimed tok_s", claim[2]),
                "quant_bits": None, "context_tokens": None,
                "speculative_decoding": None})
        else:
            raise ValueError(
                "each speed claim must be a dict or a "
                "[model_id, machine_id, tok_s] triple")
    return claims


def _check_fits_claims(value):
    """Normalise fits claims to dicts.

    Each claim names model_id, machine_id, and tier, one of vram,
    ram, nvme, or vram_plus_ram. An unknown tier is malformed and
    raises.
    """
    claims = []
    for claim in _claim_list(value, "claims_fits"):
        normalised = _id_claim(claim, "fits",
            ("model_id", "machine_id", "tier"))
        tier = _normalise_key(normalised["tier"])
        if tier not in FITS_TIERS:
            raise ValueError(
                "fits claim tier must be one of %r"
                % (list(FITS_TIERS),))
        normalised["tier"] = tier
        claims.append(normalised)
    return claims


def _check_runs_on_claims(value):
    """Normalise runs-on claims to dicts."""
    return [_id_claim(claim, "runs-on",
        ("model_id", "machine_id"))
        for claim in _claim_list(value, "claims_runs_on")]


def _check_faster_claims(value):
    """Normalise faster-than claims to dicts.

    Each claim names model_id and machine_id for the claimed-faster
    setup and other_model_id and other_machine_id for the
    comparator. A setup claimed faster than itself is malformed and
    raises; naming an unsupplied model or machine is judged by the
    audit, not here.
    """
    claims = []
    for claim in _claim_list(value, "claims_faster_than"):
        normalised = _id_claim(claim, "faster-than",
            ("model_id", "machine_id", "other_model_id",
             "other_machine_id"),
            aliases={
                "comparator_model_id": "other_model_id",
                "comparator_machine_id":
                    "other_machine_id"})
        if (normalised["model_id"]
                == normalised["other_model_id"]
                and normalised["machine_id"]
                == normalised["other_machine_id"]):
            raise ValueError(
                "a setup cannot be claimed faster "
                "than itself")
        claims.append(normalised)
    return claims


@dataclass
class SummaryRow(object):
    """The headline claims as presented.

    claims_speed lists speed claims, each a dict naming model_id,
    machine_id, tok_s, and optionally the stated conditions
    quant_bits, context_tokens, and speculative_decoding.
    claims_fits lists fits claims naming a tier. claims_runs_on
    lists runs-on claims. claims_faster_than lists faster-than
    claims against a named comparator setup. claimed_value is a
    claimed headline number and claimed_label says what it promises
    for the setup named by claimed_model_id and claimed_machine_id;
    with no label supplied the field name itself promises the
    blended ceiling, and with no setup named the claim is judged
    against the only supplied setup when there is exactly one.
    """

    claims_speed: object = None
    claims_fits: object = None
    claims_runs_on: object = None
    claims_faster_than: object = None
    claimed_value: object = None
    claimed_label: object = None
    claimed_model_id: object = None
    claimed_machine_id: object = None

    def __post_init__(self):
        self.claims_speed = _check_speed_claims(
            self.claims_speed)
        self.claims_fits = _check_fits_claims(
            self.claims_fits)
        self.claims_runs_on = _check_runs_on_claims(
            self.claims_runs_on)
        self.claims_faster_than = _check_faster_claims(
            self.claims_faster_than)
        value = _check_optional_number(
            "claimed_value", self.claimed_value)
        if value is not None and value < 0:
            raise ValueError(
                "claimed_value must not be negative")
        self.claimed_value = value
        self.claimed_label = _check_optional_id(
            "claimed_label", self.claimed_label)
        self.claimed_model_id = _check_optional_id(
            "claimed_model_id", self.claimed_model_id)
        self.claimed_machine_id = _check_optional_id(
            "claimed_machine_id", self.claimed_machine_id)
        if (self.claimed_model_id is None) != (
                self.claimed_machine_id is None):
            raise ValueError(
                "claimed_model_id and "
                "claimed_machine_id must be supplied "
                "together")


def _as_summary(row):
    if isinstance(row, SummaryRow):
        return row
    if isinstance(row, dict):
        try:
            return SummaryRow(
                **_apply_aliases(row, _SUMMARY_ALIASES))
        except TypeError as error:
            raise ValueError(str(error))
    raise ValueError("summary row must be a SummaryRow or dict")


@dataclass
class ExpertTierRun(object):
    """One supplied expert tier case.

    models, machines, and setups are lists of rows (or dicts); an
    empty list is a valid empty case, though the receipt will not
    sign READY on it. Every setup must name a supplied model and
    machine, and no model-machine pair may repeat. summary may be
    one SummaryRow, a list of them, or None when no headline was
    presented.
    """

    name: str = "expert_tier_run"
    models: object = None
    machines: object = None
    setups: object = None
    summary: object = None
    synthetic: object = False

    def __post_init__(self):
        self.name = _check_id("name", self.name)
        self.models = self._rows(
            "models", self.models, _as_model, "model_id")
        self.machines = self._rows(
            "machines", self.machines, _as_machine,
            "machine_id")
        if self.setups is None:
            raise ValueError("setups must be supplied")
        if not isinstance(self.setups, (list, tuple)):
            raise ValueError("setups must be a list of rows")
        setups = [_as_setup(row) for row in self.setups]
        model_ids = set(row.model_id for row in self.models)
        machine_ids = set(
            row.machine_id for row in self.machines)
        seen = set()
        for row in setups:
            if row.model_id not in model_ids:
                raise ValueError(
                    "setup names unsupplied model %r"
                    % row.model_id)
            if row.machine_id not in machine_ids:
                raise ValueError(
                    "setup names unsupplied machine %r"
                    % row.machine_id)
            pair = (row.model_id, row.machine_id)
            if pair in seen:
                raise ValueError(
                    "duplicate setup for model %r on "
                    "machine %r" % pair)
            seen.add(pair)
        self.setups = setups
        summary = self.summary
        if summary is None:
            summaries = []
        elif isinstance(summary, (list, tuple)):
            summaries = [_as_summary(row) for row in summary]
        else:
            summaries = [_as_summary(summary)]
        self.summary_rows = summaries
        self.summary = summaries[0] if summaries else None
        self.synthetic = _check_bool("synthetic", self.synthetic)

    @staticmethod
    def _rows(label, rows, convert, id_field):
        if rows is None:
            raise ValueError("%s must be supplied" % label)
        if not isinstance(rows, (list, tuple)):
            raise ValueError(
                "%s must be a list of rows" % label)
        converted = [convert(row) for row in rows]
        seen = set()
        for row in converted:
            row_id = getattr(row, id_field)
            if row_id in seen:
                raise ValueError(
                    "duplicate %s %r"
                    % (id_field.replace("_", " "), row_id))
            seen.add(row_id)
        return converted


_SUMMARY_KEYS = (
    "claims_speed", "claims_fits", "claims_runs_on",
    "claims_faster_than", "claimed_value", "claimed_label",
    "claimed_model_id", "claimed_machine_id")


def _run_from_dict(row):
    row = dict(row)
    # Flat supplied summary values split out;
    # mixing flat and nested forms for the
    # summary is an error.
    flat_summary = {}
    for key in list(row):
        if key in _SUMMARY_KEYS or key in _SUMMARY_ALIASES:
            flat_summary[key] = row.pop(key)
    if flat_summary:
        if "summary" in row:
            raise ValueError(
                "supply summary nested or flat, not both")
        row["summary"] = flat_summary
    row = _apply_aliases(row, _RUN_ALIASES)
    try:
        return ExpertTierRun(**row)
    except TypeError as error:
        raise ValueError(str(error))


def _as_run(run, name=None):
    if isinstance(run, ExpertTierRun):
        result = run
    elif isinstance(run, dict):
        result = _run_from_dict(run)
    elif isinstance(run, (list, tuple)):
        # A bare list of model rows: no machines,
        # no setups, no headline presented.
        result = ExpertTierRun(
            models=list(run), machines=[], setups=[])
    else:
        raise ValueError(
            "run must be an ExpertTierRun, dict, "
            "or a list of model rows")
    if name is not None:
        result = ExpertTierRun(name=name,
            models=result.models,
            machines=result.machines,
            setups=result.setups,
            summary=result.summary_rows,
            synthetic=result.synthetic)
    return result


def _ratio(numerator, denominator):
    if denominator is None or denominator == 0:
        return None
    return numerator / float(denominator)


def _tier_ceiling(bandwidth, active):
    if bandwidth is None or active is None:
        return None
    return bandwidth / float(active)


def _fits(file_size, capacity):
    if capacity is None:
        return None
    return file_size <= capacity + BAR_EPSILON


def _spill(file_size, capacity):
    if capacity is None:
        return None
    return max(0.0, file_size - capacity)


def _setup_stats(model, machine, setup):
    active = model.active_gb_per_token
    shares = dict((tier, setup.hit_share(tier))
        for tier in TIERS)
    bandwidths = dict((tier, machine.bandwidth_gb_s(tier))
        for tier in TIERS)
    capacities = dict((tier, machine.capacity_gb(tier))
        for tier in TIERS)
    ceilings = dict((tier, _tier_ceiling(
        bandwidths[tier], active)) for tier in TIERS)
    supplied_ceilings = [ceilings[tier] for tier in TIERS
        if ceilings[tier] is not None]
    if any(shares[tier] is None for tier in TIERS):
        hit_share_sum = None
        unaccounted = None
    else:
        hit_share_sum = sum(shares[tier] for tier in TIERS)
        unaccounted = 1.0 - hit_share_sum
    # The blended ceiling needs active bytes,
    # every hit share, shares that account for
    # all active bytes, and the bandwidth of
    # every tier carrying a positive share. A
    # tier with a zero share needs no bandwidth.
    blended = None
    time_per_token = None
    if (active is not None and unaccounted is not None
            and abs(unaccounted) <= BAR_EPSILON
            and all(bandwidths[tier] is not None
                for tier in TIERS if shares[tier] > 0)):
        time_per_token = active * sum(
            shares[tier] / bandwidths[tier]
            for tier in TIERS if shares[tier] > 0)
        blended = _ratio(1.0, time_per_token)
    combined_capacity = None
    if (capacities["vram"] is not None
            and capacities["ram"] is not None):
        combined_capacity = (capacities["vram"]
            + capacities["ram"])
    spill_vram = _spill(
        model.file_size_gb, capacities["vram"])
    spill_combined = _spill(
        model.file_size_gb, combined_capacity)
    measured = setup.measured_tok_s
    return {
        "model_id": model.model_id,
        "machine_id": machine.machine_id,
        "file_size_gb": model.file_size_gb,
        "bytes_read_per_token_gb": active,
        "total_params_billions":
            model.total_params_billions,
        "active_params_billions":
            model.active_params_billions,
        "experts_total": model.experts_total,
        "experts_active": model.experts_active,
        "quant_bits": model.quant_bits,
        "vram_capacity_gb": capacities["vram"],
        "ram_capacity_gb": capacities["ram"],
        "nvme_capacity_gb": capacities["nvme"],
        "vram_plus_ram_capacity_gb": combined_capacity,
        "vram_bandwidth_gb_s": bandwidths["vram"],
        "ram_bandwidth_gb_s": bandwidths["ram"],
        "nvme_bandwidth_gb_s": bandwidths["nvme"],
        "vram_hit_share": shares["vram"],
        "ram_hit_share": shares["ram"],
        "nvme_hit_share": shares["nvme"],
        "hit_share_sum": hit_share_sum,
        "unaccounted_hit_share": unaccounted,
        "fits_vram": _fits(
            model.file_size_gb, capacities["vram"]),
        "fits_ram": _fits(
            model.file_size_gb, capacities["ram"]),
        "fits_nvme": _fits(
            model.file_size_gb, capacities["nvme"]),
        "fits_vram_plus_ram": _fits(
            model.file_size_gb, combined_capacity),
        "spill_gb_beyond_vram": spill_vram,
        "spill_share_beyond_vram": _ratio(
            spill_vram, model.file_size_gb)
            if spill_vram is not None else None,
        "spill_gb_beyond_vram_plus_ram": spill_combined,
        "spill_share_beyond_vram_plus_ram": _ratio(
            spill_combined, model.file_size_gb)
            if spill_combined is not None else None,
        "vram_ceiling_tok_s": ceilings["vram"],
        "ram_ceiling_tok_s": ceilings["ram"],
        "nvme_ceiling_tok_s": ceilings["nvme"],
        "fastest_tier_ceiling_tok_s": (
            max(supplied_ceilings)
            if supplied_ceilings else None),
        "time_per_token_s": time_per_token,
        "blended_ceiling_tok_s": blended,
        "measured_tok_s": measured,
        "measured_exceeds_ceiling": (
            measured > blended * (1 + MAX_CLAIM_REL_GAP)
            + BAR_EPSILON
            if measured is not None and blended is not None
            else None),
    }


def _case_stats(run):
    models = dict((row.model_id, row) for row in run.models)
    machines = dict(
        (row.machine_id, row) for row in run.machines)
    setups = [_setup_stats(
        models[row.model_id], machines[row.machine_id], row)
        for row in run.setups]
    blended = [row["blended_ceiling_tok_s"] for row in setups
        if row["blended_ceiling_tok_s"] is not None]
    return {
        "total_models": len(run.models),
        "total_machines": len(run.machines),
        "total_setups": len(run.setups),
        "model_ids": [row.model_id for row in run.models],
        "machine_ids": [
            row.machine_id for row in run.machines],
        "setup_keys": [[row["model_id"], row["machine_id"]]
            for row in setups],
        "setups": setups,
        "spilling_setup_count": len([
            row for row in setups
            if row["fits_vram"] is False]),
        "unmeasured_setup_count": len([
            row for row in setups
            if row["blended_ceiling_tok_s"] is None]),
        "highest_blended_ceiling_tok_s": (
            max(blended) if blended else None),
        "lowest_blended_ceiling_tok_s": (
            min(blended) if blended else None),
        "summary_present": bool(run.summary_rows),
    }


def _fmt(value):
    if value is None:
        return "None"
    return "%.4f" % value


def _matches(claimed, value, quantity=None):
    if quantity in _FRACTION_QUANTITIES:
        return abs(claimed - value) \
            <= MAX_CLAIM_GAP + BAR_EPSILON
    return abs(claimed - value) <= (
        MAX_CLAIM_REL_GAP * abs(value) + BAR_EPSILON)


def _exceeds(claimed, ceiling):
    return claimed > ceiling * (1 + MAX_CLAIM_REL_GAP) \
        + BAR_EPSILON


def _structural_findings(stats):
    reviews = []
    if stats["total_models"] == 0:
        reviews.append(
            "no_models_supplied: the receipt cannot "
            "sign READY on an empty model list")
    if stats["total_machines"] == 0:
        reviews.append(
            "no_machines_supplied: the receipt "
            "cannot sign READY on an empty machine "
            "list")
    if stats["total_setups"] == 0:
        reviews.append(
            "no_setups_supplied: no model-on-machine "
            "setup was supplied, so no tier "
            "arithmetic was measured")
    for row in stats["setups"]:
        pair = "%s on %s" % (row["model_id"],
            row["machine_id"])
        if row["fits_vram"] is False:
            reviews.append(
                "model_spills_beyond_vram: %s spills "
                "%s GB past VRAM, spill share %s of "
                "the file"
                % (pair, _fmt(row["spill_gb_beyond_vram"]),
                   _fmt(row["spill_share_beyond_vram"])))
        if row["fits_vram_plus_ram"] is False:
            reviews.append(
                "model_spills_beyond_vram_plus_ram: "
                "%s spills %s GB past VRAM plus RAM, "
                "so active bytes must stream from "
                "NVMe"
                % (pair, _fmt(row[
                    "spill_gb_beyond_vram_plus_ram"])))
        if row["bytes_read_per_token_gb"] is None:
            reviews.append(
                "active_bytes_missing: %s supplies no "
                "active GB per token, so every "
                "ceiling is unmeasured" % pair)
        missing_shares = [tier for tier in TIERS
            if row["%s_hit_share" % tier] is None]
        if missing_shares:
            reviews.append(
                "hit_shares_missing: %s supplies no "
                "%s hit share, so the blended "
                "ceiling is unmeasured"
                % (pair, "/".join(missing_shares)))
        elif abs(row["unaccounted_hit_share"]) \
                > BAR_EPSILON:
            reviews.append(
                "hit_shares_unaccounted: %s hit "
                "shares sum to %s, leaving %s of "
                "active bytes unaccounted, so the "
                "blended ceiling is unmeasured"
                % (pair, _fmt(row["hit_share_sum"]),
                   _fmt(row["unaccounted_hit_share"])))
        missing_bw = [tier for tier in TIERS
            if row["%s_bandwidth_gb_s" % tier] is None]
        if missing_bw:
            reviews.append(
                "tier_bandwidth_missing: %s supplies "
                "no %s bandwidth"
                % (pair, "/".join(missing_bw)))
        if row["measured_exceeds_ceiling"]:
            reviews.append(
                "measured_speed_exceeds_ceiling: %s "
                "measured %s tok/s above its "
                "recomputed blended ceiling %s tok/s; "
                "the supplied rows contradict each "
                "other"
                % (pair, _fmt(row["measured_tok_s"]),
                   _fmt(row["blended_ceiling_tok_s"])))
    if not stats["summary_present"]:
        reviews.append(
            "no_headline_presented: no headline claim "
            "was supplied, so there is no headline "
            "for the receipt to sign")
    return reviews


def _setup_lookup(stats):
    return dict(((row["model_id"], row["machine_id"]), row)
        for row in stats["setups"])


def _unknown_blocks(prefix, claim_text, model_id,
        machine_id, models, machines, blocks):
    """Block by name on unsupplied ids.

    Returns True when either id is unknown, so the caller skips
    arithmetic it cannot do.
    """
    unknown = []
    if model_id not in models:
        unknown.append("model %r" % (model_id,))
    if machine_id not in machines:
        unknown.append("machine %r" % (machine_id,))
    if unknown:
        blocks.append(
            "%s_unknown_id: %s but %s was not "
            "supplied"
            % (prefix, claim_text, " and ".join(unknown)))
        return True
    return False


def _speed_claim_arithmetic(claim, row):
    """Miss budget and bandwidth needs for a claim.

    Every value is None when an input it needs was not supplied,
    never guessed.
    """
    active = row["bytes_read_per_token_gb"] \
        if row is not None else None
    nvme_bw = row["nvme_bandwidth_gb_s"] \
        if row is not None else None
    nvme_share = row["nvme_hit_share"] \
        if row is not None else None
    budget = None
    if active is not None and nvme_bw is not None:
        budget = nvme_bw / (active * claim["tok_s"])
    return {
        "nvme_miss_budget_share": budget,
        "required_residency_share": (
            1.0 - budget if budget is not None else None),
        "minimum_nvme_bandwidth_gb_s": (
            claim["tok_s"] * active * nvme_share
            if active is not None
            and nvme_share is not None else None),
        "minimum_nvme_bandwidth_all_nvme_gb_s": (
            claim["tok_s"] * active
            if active is not None else None),}


def _speed_claim_findings(summary, models, machines,
        setups, blocks, evaluations):
    for claim in summary.claims_speed:
        text = ("the headline claims %s tok/s for "
            "%r on %r" % (_fmt(claim["tok_s"]),
                claim["model_id"], claim["machine_id"]))
        missing_conditions = [
            field for field in ("quant_bits",
                "context_tokens", "speculative_decoding")
            if claim[field] is None]
        if missing_conditions:
            blocks.append(
                "speed_claim_conditions_missing: %s "
                "without stating %s; a speed without "
                "its conditions cannot be signed"
                % (text, ", ".join(missing_conditions)))
        row = setups.get(
            (claim["model_id"], claim["machine_id"]))
        evaluation = dict(claim)
        evaluation.update(
            _speed_claim_arithmetic(claim, row))
        evaluation["blended_ceiling_tok_s"] = (
            row["blended_ceiling_tok_s"]
            if row is not None else None)
        evaluations.append(evaluation)
        if _unknown_blocks("speed_claim", text,
                claim["model_id"], claim["machine_id"],
                models, machines, blocks):
            continue
        model = models[claim["model_id"]]
        if (claim["quant_bits"] is not None
                and model.quant_bits is not None
                and claim["quant_bits"] != model.quant_bits):
            blocks.append(
                "speed_claim_quant_mismatch: %s at %d "
                "quant bits but the model row "
                "supplies %d quant bits"
                % (text, claim["quant_bits"],
                   model.quant_bits))
        if row is None:
            blocks.append(
                "speed_claim_setup_missing: %s but no "
                "setup row pairs that model with "
                "that machine" % text)
            continue
        fastest = row["fastest_tier_ceiling_tok_s"]
        if fastest is not None and _exceeds(
                claim["tok_s"], fastest):
            blocks.append(
                "speed_claim_exceeds_fastest_tier_"
                "ceiling: %s, above even the fastest "
                "supplied tier ceiling %s tok/s"
                % (text, _fmt(fastest)))
        blended = row["blended_ceiling_tok_s"]
        if blended is None:
            blocks.append(
                "speed_claim_unmeasured: %s but the "
                "blended ceiling is unmeasured from "
                "the supplied rows (active bytes, "
                "hit shares, or tier bandwidths "
                "missing or unaccounted)" % text)
        elif _exceeds(claim["tok_s"], blended):
            blocks.append(
                "speed_claim_exceeds_ceiling: %s, "
                "above the recomputed blended "
                "ceiling %s tok/s; NVMe miss budget "
                "%s, required residency share %s"
                % (text, _fmt(blended),
                   _fmt(evaluation[
                       "nvme_miss_budget_share"]),
                   _fmt(evaluation[
                       "required_residency_share"])))


def _fits_claim_findings(summary, models, machines, blocks):
    for claim in summary.claims_fits:
        text = ("the headline claims %r fits in %s "
            "on %r" % (claim["model_id"], claim["tier"],
                claim["machine_id"]))
        if _unknown_blocks("fits_claim", text,
                claim["model_id"], claim["machine_id"],
                models, machines, blocks):
            continue
        model = models[claim["model_id"]]
        machine = machines[claim["machine_id"]]
        if claim["tier"] == "vram_plus_ram":
            capacities = [machine.capacity_gb("vram"),
                machine.capacity_gb("ram")]
            capacity = (sum(capacities)
                if all(value is not None
                    for value in capacities) else None)
        else:
            capacity = machine.capacity_gb(claim["tier"])
        if capacity is None:
            blocks.append(
                "fits_claim_capacity_unmeasured: %s "
                "but no %s capacity was supplied"
                % (text, claim["tier"]))
        elif not _fits(model.file_size_gb, capacity):
            blocks.append(
                "fits_claim_exceeds_capacity: %s but "
                "the file is %s GB against %s GB of "
                "supplied capacity"
                % (text, _fmt(model.file_size_gb),
                   _fmt(capacity)))


def _runs_on_claim_findings(summary, models, machines,
        blocks):
    for claim in summary.claims_runs_on:
        text = ("the headline claims %r runs on %r"
            % (claim["model_id"], claim["machine_id"]))
        if _unknown_blocks("runs_on_claim", text,
                claim["model_id"], claim["machine_id"],
                models, machines, blocks):
            continue
        model = models[claim["model_id"]]
        capacity = machines[
            claim["machine_id"]].capacity_gb("nvme")
        if capacity is None:
            blocks.append(
                "runs_on_claim_storage_unmeasured: %s "
                "but no NVMe capacity was supplied "
                "to check the file against" % text)
        elif not _fits(model.file_size_gb, capacity):
            blocks.append(
                "runs_on_claim_exceeds_storage: %s "
                "but the file is %s GB against %s GB "
                "of supplied NVMe capacity"
                % (text, _fmt(model.file_size_gb),
                   _fmt(capacity)))


def _faster_claim_findings(summary, models, machines,
        setups, blocks):
    for claim in summary.claims_faster_than:
        text = ("the headline claims %r on %r is "
            "faster than %r on %r"
            % (claim["model_id"], claim["machine_id"],
               claim["other_model_id"],
               claim["other_machine_id"]))
        unknown = _unknown_blocks(
            "faster_claim", text, claim["model_id"],
            claim["machine_id"], models, machines, blocks)
        unknown = _unknown_blocks(
            "faster_claim", text, claim["other_model_id"],
            claim["other_machine_id"], models, machines,
            blocks) or unknown
        if unknown:
            continue
        row = setups.get(
            (claim["model_id"], claim["machine_id"]))
        other = setups.get((claim["other_model_id"],
            claim["other_machine_id"]))
        if row is None or other is None:
            blocks.append(
                "faster_claim_setup_missing: %s but a "
                "comparator setup row was not "
                "supplied" % text)
            continue
        if (row["measured_tok_s"] is None
                or other["measured_tok_s"] is None):
            blocks.append(
                "faster_claim_unmeasured: %s but "
                "measured tok/s was not supplied for "
                "both setups; ceilings are upper "
                "bounds, not speeds" % text)
            continue
        if row["measured_tok_s"] <= \
                other["measured_tok_s"] + BAR_EPSILON:
            blocks.append(
                "faster_claim_contradicted: %s but "
                "the supplied measured speeds are %s "
                "and %s tok/s"
                % (text, _fmt(row["measured_tok_s"]),
                   _fmt(other["measured_tok_s"])))


def _value_claim_findings(summary, models, machines,
        setups, stats, blocks):
    claimed = summary.claimed_value
    if claimed is None:
        return
    label = summary.claimed_label
    if label is None:
        key = "blended_ceiling_tok_s"
        label = "claimed_value"
        generic = False
    else:
        normalised = _normalise_key(label)
        generic = normalised in _GENERIC_LABELS
        key = CLAIM_LABELS.get(normalised)
        if key is None:
            blocks.append(
                "unrecognised_claim_label: claimed "
                "label %r does not name a quantity "
                "this receipt recomputes" % (label,))
            return
    if summary.claimed_model_id is not None:
        pair = (summary.claimed_model_id,
            summary.claimed_machine_id)
        if _unknown_blocks("headline_claim",
                "the headline claims %s %s for %r on %r"
                % (label, _fmt(claimed), pair[0], pair[1]),
                pair[0], pair[1], models, machines,
                blocks):
            return
        row = setups.get(pair)
        if row is None:
            blocks.append(
                "headline_claim_setup_missing: "
                "claimed %s %s for %r on %r but no "
                "setup row pairs that model with "
                "that machine"
                % (label, _fmt(claimed), pair[0], pair[1]))
            return
    elif len(stats["setups"]) == 1:
        row = stats["setups"][0]
    else:
        blocks.append(
            "headline_claim_setup_unspecified: "
            "claimed %s %s without naming a setup, "
            "and %d setups were supplied"
            % (label, _fmt(claimed),
               len(stats["setups"])))
        return
    if generic and (row["fits_vram"] is False
            or row["blended_ceiling_tok_s"] is None):
        blocks.append(
            "generic_headline_over_spilling_or_"
            "unmeasured_setup: generic headline %r "
            "promises the blended ceiling for %r on "
            "%r, but that setup spills past VRAM or "
            "its ceiling is unmeasured"
            % (label, row["model_id"],
               row["machine_id"]))
    value = row[key]
    if value is None:
        blocks.append(
            "headline_without_measurement: claimed "
            "%s %s but the supplied rows do not "
            "measure that quantity"
            % (label, _fmt(claimed)))
        return
    if generic and (row["fits_vram"] is False
            or row["blended_ceiling_tok_s"] is None):
        return
    if not _matches(claimed, value, key):
        blocks.append(
            "claimed_value_mismatch: claimed %s %s "
            "differs from recomputed %s %s by more "
            "than tolerance"
            % (label, _fmt(claimed), key, _fmt(value)))


def _claim_findings(run, stats, blocks):
    models = dict((row.model_id, row) for row in run.models)
    machines = dict(
        (row.machine_id, row) for row in run.machines)
    setups = _setup_lookup(stats)
    evaluations = []
    for summary in run.summary_rows:
        _speed_claim_findings(summary, models, machines,
            setups, blocks, evaluations)
        _fits_claim_findings(
            summary, models, machines, blocks)
        _runs_on_claim_findings(
            summary, models, machines, blocks)
        _faster_claim_findings(summary, models, machines,
            setups, blocks)
        _value_claim_findings(summary, models, machines,
            setups, stats, blocks)
    stats["speed_claim_evaluations"] = evaluations


@dataclass
class ExpertTierReceipt(object):
    """The audit receipt.

    verdict is READY, REVIEW, or BLOCK over the whole case. blocks
    and reviews are named findings with the numbers behind them.
    stats carries every recomputed quantity, including per-setup
    rows and speed claim evaluations.
    """

    name: str
    verdict: str
    synthetic: bool
    stats: dict
    blocks: list = field(default_factory=list)
    reviews: list = field(default_factory=list)

    def to_dict(self):
        return {"name": self.name, "verdict": self.verdict,
            "synthetic": self.synthetic,
            "stats": self.stats, "blocks": list(self.blocks),
            "reviews": list(self.reviews),
            "prior_art": [dict(entry)
                for entry in PRIOR_ART_REGISTRY],}

    def __getitem__(self, key):
        return self.to_dict()[key]


def audit_expert_tier(run, name=None):
    """Audit one supplied expert tier case.

    Accepts an ExpertTierRun, a run dict (nested or flat summary),
    or a bare list of model rows. Verdict is BLOCK when any finding
    blocks, else REVIEW when any finding reviews, else READY.
    """
    run = _as_run(run, name=name)
    stats = _case_stats(run)
    blocks = []
    reviews = _structural_findings(stats)
    _claim_findings(run, stats, blocks)
    if blocks:
        verdict = "BLOCK"
    elif reviews:
        verdict = "REVIEW"
    else:
        verdict = "READY"
    stats["auditor_bars"] = {
        "max_claim_rel_gap": MAX_CLAIM_REL_GAP,
        "max_claim_gap": MAX_CLAIM_GAP,
        "note": "auditor bars, not paper findings",}
    stats["quantity_bases"] = dict(QUANTITY_BASES)
    return ExpertTierReceipt(name=run.name,
        verdict=verdict, synthetic=run.synthetic,
        stats=stats, blocks=blocks, reviews=reviews)


# Family-style alias: audit_run(rows).
audit_run = audit_expert_tier


def expert_tier_breakdown(run):
    """Per-setup recomputed tier values."""
    stats = audit_expert_tier(run).stats
    keys = ("total_models", "total_machines",
        "total_setups", "spilling_setup_count",
        "unmeasured_setup_count",
        "highest_blended_ceiling_tok_s",
        "lowest_blended_ceiling_tok_s", "setups",
        "speed_claim_evaluations")
    return dict((key, stats[key]) for key in keys)


def summary(receipt):
    """One-line plain summary of the case."""
    stats = receipt.stats
    lines = ["%s: %s (synthetic=%s)" % (
        receipt.name, receipt.verdict, receipt.synthetic)]
    lines.append("models %d machines %d setups %d "
        "spilling %d unmeasured %d highest-ceiling %s" % (
            stats["total_models"], stats["total_machines"],
            stats["total_setups"],
            stats["spilling_setup_count"],
            stats["unmeasured_setup_count"],
            _fmt(stats["highest_blended_ceiling_tok_s"])))
    return "\n".join(lines)


def _model(**overrides):
    """Deterministic synthetic supplied model.

    A 12 GB file reading 2 GB of active bytes per token at 4 quant
    bits, unless stated.
    """
    values = {"model_id": "moe-a", "file_size_gb": 12.0,
        "active_gb_per_token": 2.0,
        "total_params_billions": 66.0,
        "active_params_billions": 8.0,
        "experts_total": 64, "experts_active": 8,
        "quant_bits": 4}
    values.update(overrides)
    return ModelRow(**values)


def _machine(**overrides):
    """Deterministic synthetic supplied machine.

    16 GB VRAM at 200 GB/s, 64 GB RAM at 20 GB/s, 512 GB NVMe at 5
    GB/s, unless stated. Round supplied inputs, not measurements of
    any real machine.
    """
    values = {"machine_id": "box-a",
        "vram_capacity_gb": 16.0, "ram_capacity_gb": 64.0,
        "nvme_capacity_gb": 512.0,
        "vram_bandwidth_gb_s": 200.0,
        "ram_bandwidth_gb_s": 20.0,
        "nvme_bandwidth_gb_s": 5.0}
    values.update(overrides)
    return MachineRow(**values)


def _setup(**overrides):
    """Deterministic synthetic supplied setup.

    Hit shares 0.8 VRAM, 0.15 RAM, 0.05 NVMe. With 2 GB active per
    token the blended time per token is 2 * (0.8/200 + 0.15/20 +
    0.05/5) = 0.043 s, a ceiling of about 23.2558 tok/s.
    """
    values = {"model_id": "moe-a", "machine_id": "box-a",
        "vram_hit_share": 0.8, "ram_hit_share": 0.15,
        "nvme_hit_share": 0.05}
    values.update(overrides)
    return SetupRow(**values)


def _speed(tok_s=20.0, **overrides):
    """One synthetic speed claim with conditions."""
    claim = {"model_id": "moe-a", "machine_id": "box-a",
        "tok_s": tok_s, "quant_bits": 4,
        "context_tokens": 8192,
        "speculative_decoding": False}
    claim.update(overrides)
    return claim


def _claims(**kwargs):
    return SummaryRow(**kwargs)


def _scenario(name, claims=None, models=None,
        machines=None, setups=None):
    return ExpertTierRun(name=name,
        models=[_model()] if models is None else models,
        machines=[_machine()] if machines is None
            else machines,
        setups=[_setup()] if setups is None else setups,
        summary=_claims() if claims is None else claims,
        synthetic=True)


def reference_scenarios():
    """Synthetic reference scenarios.

    Each entry is one supplied case with round numbers: a 12 GB
    model reading 2 GB per token on a machine with 16 GB VRAM at 200
    GB/s, 64 GB RAM at 20 GB/s, and 512 GB NVMe at 5 GB/s, hit
    shares 0.8/0.15/0.05, so tier ceilings are 100/10/2.5 tok/s and
    the blended ceiling is about 23.2558 tok/s, unless stated. Tests
    pin the verdict and headline numbers of every scenario. Labelled
    synthetic; not measurements of any model, machine, drive, or
    engine.
    """
    # A 32 GB file spills 16 GB past VRAM, a
    # spill share of 0.5, but fits RAM.
    spilling = [_model(file_size_gb=32.0)]
    unmeasured = [_setup(vram_hit_share=None,
        ram_hit_share=None, nvme_hit_share=None)]
    # Comparator setup measured faster than the
    # claimed-faster one; both below ceiling.
    comparator_models = [_model(),
        _model(model_id="moe-b")]
    comparator_setups = [_setup(measured_tok_s=10.0),
        _setup(model_id="moe-b", measured_tok_s=12.0)]
    return [
        _scenario("clean_tier_ready",
            claims=_claims(claims_speed=[_speed()],
                claims_fits=[["moe-a", "box-a", "vram"]],
                claims_runs_on=[["moe-a", "box-a"]],
                claimed_value=23.2558,
                claimed_label="blended_ceiling_tok_s")),
        _scenario("speed_exceeds_ceiling_block",
            claims=_claims(claims_speed=[_speed(30.0)])),
        _scenario("speed_unmeasured_no_hit_shares_block",
            claims=_claims(claims_speed=[_speed()]),
            setups=unmeasured),
        _scenario("speed_conditions_missing_block",
            claims=_claims(claims_speed=[
                ["moe-a", "box-a", 20.0]])),
        _scenario("fits_vram_spill_block", models=spilling,
            claims=_claims(
                claims_fits=[["moe-a", "box-a", "vram"]])),
        _scenario("faster_than_contradicted_block",
            models=comparator_models,
            setups=comparator_setups,
            claims=_claims(claims_faster_than=[
                ["moe-a", "box-a", "moe-b", "box-a"]])),
        _scenario("faster_than_unmeasured_block",
            models=comparator_models,
            setups=[_setup(), _setup(model_id="moe-b")],
            claims=_claims(claims_faster_than=[
                ["moe-a", "box-a", "moe-b", "box-a"]])),
        _scenario("generic_headline_spilling_block",
            models=spilling,
            claims=_claims(claimed_value=23.2558,
                claimed_label="overall")),
        _scenario("generic_headline_unmeasured_block",
            setups=unmeasured,
            claims=_claims(claimed_value=20.0,
                claimed_label="headline")),
        _scenario("spill_review_no_claim", models=spilling),
        _scenario("empty_case_review", models=[],
            machines=[], setups=[]),
        _scenario("unknown_model_speed_block",
            claims=_claims(claims_speed=[
                _speed(model_id="ghost")])),
        _scenario("runs_on_storage_block",
            models=[_model(file_size_gb=600.0)],
            claims=_claims(
                claims_runs_on=[["moe-a", "box-a"]])),
        _scenario("measured_exceeds_ceiling_review",
            setups=[_setup(measured_tok_s=30.0)]),
        _scenario("hit_shares_unaccounted_review",
            setups=[_setup(ram_hit_share=0.10)]),
    ]


# Family-style alias.
reference_runs = reference_scenarios


def labeled_rows(date="2027-01-01"):
    """Labeled rows from actually running audits.

    One row per reference scenario, carrying the verdict and the
    recomputed quantities the receipt computed. Synthetic
    throughout.
    """
    rows = []
    for run in reference_scenarios():
        receipt = audit_expert_tier(run)
        stats = receipt.stats
        first = stats["setups"][0] if stats["setups"] \
            else {}
        rows.append({"module": "expert_tier_receipt",
            "scenario": run.name, "synthetic": True,
            "verdict": receipt.verdict,
            "total_models": stats["total_models"],
            "total_machines": stats["total_machines"],
            "total_setups": stats["total_setups"],
            "spilling_setup_count":
                stats["spilling_setup_count"],
            "unmeasured_setup_count":
                stats["unmeasured_setup_count"],
            "blended_ceiling_tok_s":
                first.get("blended_ceiling_tok_s"),
            "spill_share_beyond_vram":
                first.get("spill_share_beyond_vram"),
            "blocks": receipt.blocks,
            "reviews": receipt.reviews,
            "date": date,})
    return rows


__all__ = ["ModelRow", "MachineRow", "SetupRow",
    "SummaryRow", "ExpertTierRun", "ExpertTierReceipt",
    "audit_expert_tier", "audit_run",
    "expert_tier_breakdown", "summary",
    "reference_scenarios", "reference_runs",
    "labeled_rows", "QUANTITY_BASES",
    "PRIOR_ART_REGISTRY", "CLAIM_LABELS", "TIERS",
    "FITS_TIERS", "MAX_CLAIM_REL_GAP", "MAX_CLAIM_GAP",]
