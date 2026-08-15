from scraper.utils.atomic import atomic_write_text


def test_atomic_write_creates_file_with_content(tmp_path):
    path = tmp_path / "sub" / "file.txt"
    result = atomic_write_text(path, "hello")

    assert result == path
    assert path.read_text(encoding="utf-8") == "hello"


def test_atomic_write_overwrites_existing_file(tmp_path):
    path = tmp_path / "file.txt"
    atomic_write_text(path, "first")
    atomic_write_text(path, "second")

    assert path.read_text(encoding="utf-8") == "second"


def test_atomic_write_leaves_no_temp_files_behind(tmp_path):
    path = tmp_path / "file.txt"
    atomic_write_text(path, "content")

    leftovers = [p for p in tmp_path.iterdir() if p != path]
    assert leftovers == []


def test_atomic_write_creates_parent_directories(tmp_path):
    path = tmp_path / "a" / "b" / "c" / "file.txt"
    atomic_write_text(path, "nested")

    assert path.exists()
    assert path.read_text(encoding="utf-8") == "nested"
