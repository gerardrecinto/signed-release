from pathlib import Path

from conan import ConanFile
from conan.tools.cmake import CMake, cmake_layout


class FramecheckConan(ConanFile):
    name = "framecheck"
    license = "MIT"
    url = "https://github.com/gerardrecinto/signed-release"
    description = "CRC-checked command frames between a host and a motor controller"
    settings = "os", "compiler", "build_type", "arch"
    options = {"shared": [True, False], "fPIC": [True, False]}
    default_options = {"shared": False, "fPIC": True}
    exports_sources = ("CMakeLists.txt", "VERSION", "include/*", "src/*", "tests/*",
                       "!*__pycache__*")
    generators = "CMakeToolchain"

    def set_version(self):
        self.version = Path(self.recipe_folder, "VERSION").read_text().strip()

    def config_options(self):
        if self.settings.os == "Windows":
            del self.options.fPIC

    def layout(self):
        cmake_layout(self)

    def build(self):
        cmake = CMake(self)
        cmake.configure()
        cmake.build()
        cmake.ctest(cli_args=["--output-on-failure"])

    def package(self):
        CMake(self).install()

    def package_info(self):
        self.cpp_info.libs = ["framecheck"]
