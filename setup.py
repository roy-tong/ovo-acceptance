from pathlib import Path

from setuptools import find_packages, setup
from setuptools.command.build_py import build_py

ROOT = Path(__file__).resolve().parent


class BuildPy(build_py):
    def run(self):
        super().run()
        for package in ("ovo_acceptance", "ovo_content"):
            self.copy_tree(str(ROOT / "contracts"), str(Path(self.build_lib) / package / "contracts"))
        self.copy_tree(str(ROOT / "knowledge"), str(Path(self.build_lib) / "ovo_content" / "knowledge"))


setup(
    name="ovo-lab",
    version="0.4.2",
    description="OVO Lab shared contracts, acceptance, content knowledge and research registry",
    long_description=(ROOT / "README.md").read_text(encoding="utf-8"),
    long_description_content_type="text/markdown",
    python_requires=">=3.9",
    license="MIT",
    packages=find_packages(exclude=("tests", "tests.*")),
    package_data={"ovo_acceptance": ["contracts/*.json"],
                  "ovo_content": ["contracts/*.json", "knowledge/*.json", "knowledge/*/*.json"]},
    cmdclass={"build_py": BuildPy},
    entry_points={"console_scripts": ["ovo-acceptance=ovo_acceptance.cli:main",
                                       "ovo-content=ovo_content.cli:main"]},
)
