import itertools
import random

import pytest

from osintoscope.scoring import (
    TfidfIndex,
    cosine,
    dhash,
    edge_confidence,
    explain,
    hamming,
    handle_similarity,
    hash_similarity,
    jaro,
    jaro_winkler,
    noisy_or,
    normalize_handle,
    text_similarity,
    tokenize,
)
from osintoscope.scoring.phash import hash_to_hex, hex_to_hash, resize_gray

# ---- Jaro-Winkler ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        ("MARTHA", "MARHTA", 0.9611),
        ("DIXON", "DICKSONX", 0.8133),
        ("DWAYNE", "DUANE", 0.84),
        ("abc", "abc", 1.0),
        ("abc", "xyz", 0.0),
    ],
)
def test_jaro_winkler_known_values(a, b, expected):
    assert jaro_winkler(a, b) == pytest.approx(expected, abs=1e-4)


def test_jaro_known_value_and_edge_cases():
    assert jaro("MARTHA", "MARHTA") == pytest.approx(0.9444, abs=1e-4)
    assert jaro("", "") == 1.0
    assert jaro("a", "") == 0.0
    with pytest.raises(ValueError):
        jaro_winkler("a", "b", prefix_weight=0.5)


def test_jaro_winkler_is_symmetric_bounded_and_rewards_prefix():
    rng = random.Random(7)
    alphabet = "abcde_9"
    for _ in range(300):
        a = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 9)))
        b = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 9)))
        score = jaro_winkler(a, b)
        assert 0.0 <= score <= 1.0
        assert score == pytest.approx(jaro_winkler(b, a))
        assert score >= jaro(a, b) - 1e-12
    assert jaro_winkler("prefixabc", "prefixabd") > jaro("prefixabc", "prefixabd")


def test_handle_normalisation_and_similarity():
    assert normalize_handle("Dark_Fox-99") == "darkfox99"
    assert normalize_handle("Zoë.Müller") == "zoemuller"
    assert handle_similarity("Dark_Fox-99", "darkfox99") == 1.0
    assert handle_similarity("dark_fox_99", "dark_fox_98") > 0.9
    assert handle_similarity("dark_fox_99", "blue_whale_12") < 0.5


# ---- TF-IDF ---------------------------------------------------------------------------


def test_tokenize_drops_filler_and_accents():
    assert tokenize("The Café-owner, and a Python dev!") == ["cafe", "owner", "python", "dev"]
    assert tokenize("") == []


def test_cosine_basic_properties():
    assert cosine({"a": 1.0}, {"a": 1.0}) == pytest.approx(1.0)
    assert cosine({"a": 1.0}, {"b": 1.0}) == 0.0
    assert cosine({}, {"a": 1.0}) == 0.0


def test_text_similarity_identical_disjoint_and_partial():
    assert text_similarity("security researcher in berlin", "security researcher in berlin") == (
        pytest.approx(1.0)
    )
    assert text_similarity("alpha beta", "gamma delta") == 0.0
    partial = text_similarity("python developer berlin", "python developer paris")
    assert 0.0 < partial < 1.0


def test_rare_shared_words_count_more_than_common_ones():
    corpus = [
        "linux admin blog",
        "linux fan page",
        "linux news feed",
        "linux gamer clips",
        "kubernetes operator guide",
        "kubernetes operator notes",
    ]
    index = TfidfIndex(corpus)
    shares_common = index.similarity("linux admin", "linux gamer")
    shares_rare = index.similarity("kubernetes admin", "kubernetes gamer")
    assert index.idf("kubernetes") > index.idf("linux")
    assert shares_rare > 0 and shares_common > 0
    assert index.similarity_of(0, 0) == pytest.approx(1.0)
    best = index.most_similar("kubernetes operator", top=2)
    assert {i for i, _ in best} == {4, 5}
    assert index.most_similar("zzz qqq") == []


# ---- Noisy-OR -------------------------------------------------------------------------


def test_noisy_or_values():
    assert noisy_or([]) == 0.0
    assert noisy_or([0.7]) == pytest.approx(0.7)
    assert noisy_or([0.6, 0.5]) == pytest.approx(0.8)
    assert noisy_or([0.3, 1.0]) == 1.0
    assert noisy_or([0.0, 0.0]) == 0.0
    assert noisy_or([0.8, 0.8], weights=[0.5, 0.5]) == pytest.approx(1 - 0.6 * 0.6)


def test_noisy_or_properties():
    rng = random.Random(3)
    for _ in range(200):
        scores = [rng.random() for _ in range(rng.randint(1, 6))]
        combined = noisy_or(scores)
        assert max(scores) - 1e-12 <= combined <= 1.0
        shuffled = scores[:]
        rng.shuffle(shuffled)
        assert noisy_or(shuffled) == pytest.approx(combined)
        assert noisy_or([*scores, 0.4]) >= combined  # extra evidence never lowers confidence


def test_noisy_or_rejects_bad_input():
    for bad in ([1.2], [-0.1]):
        with pytest.raises(ValueError):
            noisy_or(bad)
    for bad in (["x"], [True]):
        with pytest.raises(TypeError):
            noisy_or(bad)
    with pytest.raises(ValueError):
        noisy_or([0.5], weights=[0.5, 0.5])
    with pytest.raises(ValueError):
        noisy_or([0.5], weights=[2.0])


def test_explain_builds_up_to_the_same_answer():
    steps = explain({"same handle": 0.6, "bio match": 0.5})
    assert [s["signal"] for s in steps] == ["same handle", "bio match"]
    assert steps[0]["confidence_so_far"] == pytest.approx(0.6)
    assert steps[-1]["confidence_so_far"] == pytest.approx(noisy_or([0.6, 0.5]))
    assert edge_confidence(0.0) == 0.01
    assert edge_confidence(0.5) == 0.5
    assert edge_confidence(1.0) == 1.0


# ---- perceptual hash ------------------------------------------------------------------


def random_image(seed: int, size: int = 32) -> list[list[float]]:
    rng = random.Random(seed)
    return [[float(rng.randint(0, 255)) for _ in range(size)] for _ in range(size)]


def test_resize_gray_averages_blocks():
    image = [[0, 0, 100, 100], [0, 0, 100, 100]]
    assert resize_gray(image, 2, 1) == [[0.0, 100.0]]
    with pytest.raises(ValueError):
        resize_gray([], 2, 2)
    with pytest.raises(ValueError):
        resize_gray([[1, 2], [3]], 2, 2)


def test_same_picture_hashes_the_same_even_when_resized_or_brightened():
    image = random_image(1, 32)
    original = dhash(image)
    brighter = [[min(255.0, p + 20) for p in row] for row in image]
    contrast = [[p * 0.8 for p in row] for row in image]
    doubled = [[p for p in row for _ in (0, 1)] for row in image for _ in (0, 1)]  # 64x64
    assert hamming(original, dhash(doubled)) == 0
    assert hamming(original, dhash(contrast)) == 0
    assert hamming(original, dhash(brighter)) <= 8


def test_slight_noise_stays_close_and_unrelated_images_are_far():
    base = random_image(2, 48)
    rng = random.Random(5)
    noisy = [[p + rng.uniform(-3, 3) for p in row] for row in base]
    close = hamming(dhash(base), dhash(noisy))
    others = [hamming(dhash(base), dhash(random_image(seed, 48))) for seed in range(10, 30)]
    assert close <= 6
    assert min(others) > close
    assert sum(others) / len(others) > 20  # unrelated images differ in about half the 64 bits


def test_hash_helpers():
    value = dhash(random_image(9))
    assert 0 <= value < 2**64
    assert hex_to_hash(hash_to_hex(value)) == value
    assert len(hash_to_hex(0)) == 16
    assert hamming(0b1011, 0b0001) == 2
    assert hash_similarity(value, value) == 1.0
    assert hash_similarity(0, 2**64 - 1) == 0.0
    assert hamming(value, ~value & (2**64 - 1)) == 64


def test_hash_distances_are_symmetric_and_obey_triangle_inequality():
    hashes = [dhash(random_image(seed)) for seed in range(6)]
    for a, b, c in itertools.permutations(hashes, 3):
        assert hamming(a, b) == hamming(b, a)
        assert hamming(a, c) <= hamming(a, b) + hamming(b, c)


def test_dhash_from_real_image_file(tmp_path):
    pil = pytest.importorskip("PIL.Image")
    from osintoscope.scoring.phash import dhash_from_image

    rng = random.Random(4)
    image = pil.new("L", (40, 40))
    image.putdata([rng.randint(0, 255) for _ in range(1600)])
    path = tmp_path / "a.png"
    image.save(path)
    bigger = image.resize((120, 120))
    path2 = tmp_path / "b.png"
    bigger.save(path2)
    assert hamming(dhash_from_image(str(path)), dhash_from_image(str(path2))) <= 8
