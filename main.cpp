#include <iostream>
#include <string_view>

#ifndef SHIELD_VERSION
#define SHIELD_VERSION "0.1.0"
#endif

int main(int argc, char* argv[]) {
    if (argc == 2 && std::string_view(argv[1]) == "--version") {
        std::cout << "SHIELD C++ build diagnostic " << SHIELD_VERSION << '\n';
        return 0;
    }
    if (argc == 2 && (std::string_view(argv[1]) == "--help" ||
                      std::string_view(argv[1]) == "-h")) {
        std::cout << "SHIELD C++ build diagnostic\n"
                  << "Use the Python CLI for image change assessment:\n"
                  << "python -m shield assess --before before.png --after after.png\n";
        return 0;
    }
    if (argc != 1) {
        std::cerr << "Usage: shield_cpp [--help|--version]\n";
        return 2;
    }
    std::cout << "SHIELD native build diagnostic is ready.\n"
              << "Use the Python CLI for image change assessment.\n";
    return 0;
}
