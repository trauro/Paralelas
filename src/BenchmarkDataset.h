#pragma once

#include <opencv2/imgcodecs.hpp>
#include "BoolVolume.h"

#include <algorithm>
#include <cctype>
#include <filesystem>
#include <stdexcept>
#include <string>
#include <vector>

namespace benchmark_dataset {

inline bool natural_less(const std::filesystem::path& left,
                         const std::filesystem::path& right) {
    const std::string a = left.filename().string();
    const std::string b = right.filename().string();
    std::size_t i = 0;
    std::size_t j = 0;

    while (i < a.size() && j < b.size()) {
        const unsigned char ca = static_cast<unsigned char>(a[i]);
        const unsigned char cb = static_cast<unsigned char>(b[j]);
        if (std::isdigit(ca) && std::isdigit(cb)) {
            std::size_t end_a = i;
            std::size_t end_b = j;
            while (end_a < a.size() &&
                   std::isdigit(static_cast<unsigned char>(a[end_a]))) {
                ++end_a;
            }
            while (end_b < b.size() &&
                   std::isdigit(static_cast<unsigned char>(b[end_b]))) {
                ++end_b;
            }

            const std::string number_a = a.substr(i, end_a - i);
            const std::string number_b = b.substr(j, end_b - j);
            const std::size_t significant_a = number_a.find_first_not_of('0');
            const std::size_t significant_b = number_b.find_first_not_of('0');
            const std::string value_a = significant_a == std::string::npos
                ? "0" : number_a.substr(significant_a);
            const std::string value_b = significant_b == std::string::npos
                ? "0" : number_b.substr(significant_b);

            if (value_a.size() != value_b.size()) {
                return value_a.size() < value_b.size();
            }
            if (value_a != value_b) {
                return value_a < value_b;
            }
            if (number_a.size() != number_b.size()) {
                return number_a.size() < number_b.size();
            }
            i = end_a;
            j = end_b;
            continue;
        }

        const char lower_a = static_cast<char>(std::tolower(ca));
        const char lower_b = static_cast<char>(std::tolower(cb));
        if (lower_a != lower_b) {
            return lower_a < lower_b;
        }
        ++i;
        ++j;
    }

    return a.size() < b.size();
}

inline cv::Mat read_grayscale(const std::filesystem::path& path) {
    cv::Mat image = cv::imread(path.string(), cv::IMREAD_GRAYSCALE);
    if (image.empty()) {
        throw std::runtime_error("Unable to load PNG image: " + path.string());
    }
    return image;
}

inline cv::Mat read_image_pair(const std::filesystem::path& first_path,
                               const std::filesystem::path& second_path,
                               cv::Mat& second) {
    cv::Mat first = read_grayscale(first_path);
    second = read_grayscale(second_path);
    if (first.size() != second.size()) {
        throw std::runtime_error("2D input images have different dimensions");
    }
    return first;
}

inline std::vector<cv::Mat> read_png_stack(const std::filesystem::path& directory) {
    if (!std::filesystem::is_directory(directory)) {
        throw std::runtime_error("3D input is not a directory: " + directory.string());
    }

    std::vector<std::filesystem::path> paths;
    for (const auto& entry : std::filesystem::directory_iterator(directory)) {
        if (!entry.is_regular_file()) {
            continue;
        }
        std::string extension = entry.path().extension().string();
        std::transform(extension.begin(), extension.end(), extension.begin(),
                       [](unsigned char ch) {
                           return static_cast<char>(std::tolower(ch));
                       });
        if (extension == ".png") {
            paths.push_back(entry.path());
        }
    }
    std::sort(paths.begin(), paths.end(), natural_less);
    if (paths.empty()) {
        throw std::runtime_error("3D input directory contains no PNG slices: " +
                                 directory.string());
    }

    std::vector<cv::Mat> slices;
    slices.reserve(paths.size());
    for (const auto& path : paths) {
        cv::Mat image = read_grayscale(path);
        if (!slices.empty() && image.size() != slices.front().size()) {
            throw std::runtime_error("3D input slices have inconsistent dimensions");
        }
        slices.push_back(std::move(image));
    }
    return slices;
}

inline void prepare_2d_mask(const cv::Mat& image, bool* destination) {
    for (int y = 0; y < image.rows; ++y) {
        const unsigned char* row = image.ptr<unsigned char>(y);
        for (int x = 0; x < image.cols; ++x) {
            destination[y * image.cols + x] = row[x] > 0;
        }
    }
}

inline void prepare_3d_volume(const std::vector<cv::Mat>& slices,
                              Volume* destination) {
    for (int z = 0; z < destination->getDepth(); ++z) {
        const cv::Mat& image = slices[static_cast<std::size_t>(z)];
        for (int y = 0; y < image.rows; ++y) {
            const unsigned char* row = image.ptr<unsigned char>(y);
            for (int x = 0; x < image.cols; ++x) {
                destination->setVoxelValue(row[x] > 0, x, y, z);
            }
        }
    }
}

}  // namespace benchmark_dataset
