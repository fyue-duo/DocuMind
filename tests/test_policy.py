from app.rag.policy import should_refuse


def ctx(*distances):
    return [{"distance": distance} for distance in distances]


def test_empty_or_missing_distance_refuses():
    assert should_refuse([], 0.5) is True
    assert should_refuse([{"source": "a.md"}], 0.5) is True


def test_distance_threshold():
    assert should_refuse(ctx(0.6), 0.5) is True
    assert should_refuse(ctx(0.5), 0.5) is False
    assert should_refuse(ctx(0.4), 0.5) is False


def test_uses_best_distance():
    assert should_refuse(ctx(0.9, 0.2), 0.5) is False