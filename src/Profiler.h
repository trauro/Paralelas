#pragma once

#include <chrono>
#include <string>
#include <iostream>
#include <fstream>
#include <cstring>
#include <sys/resource.h>

class Profiler {
private:
    std::chrono::high_resolution_clock::time_point start_time;
    std::chrono::high_resolution_clock::time_point end_time;
    struct rusage usage_start, usage_end;
    std::string phase_name;
    bool started = false;

public:
    Profiler() {}

    void begin(const std::string& name) {
        phase_name = name;
        start_time = std::chrono::high_resolution_clock::now();
        getrusage(RUSAGE_SELF, &usage_start);
        started = true;
    }

    void end() {
        if (!started) return;
        end_time = std::chrono::high_resolution_clock::now();
        getrusage(RUSAGE_SELF, &usage_end);
        started = false;
    }

    double elapsed_seconds() const {
        auto duration = std::chrono::duration_cast<std::chrono::nanoseconds>(
            end_time - start_time);
        return duration.count() / 1e9;
    }

    double elapsed_milliseconds() const {
        auto duration = std::chrono::duration_cast<std::chrono::nanoseconds>(
            end_time - start_time);
        return duration.count() / 1e6;
    }

    double get_peak_rss_mb() const {
        return (usage_end.ru_maxrss) / 1024.0;
    }

    double get_current_rss_mb() const {
        return (usage_end.ru_maxrss) / 1024.0;
    }

    double get_cpu_time() const {
        double user_time = (double)usage_end.ru_utime.tv_sec + 
                          (double)usage_end.ru_utime.tv_usec / 1e6;
        double sys_time = (double)usage_end.ru_stime.tv_sec + 
                         (double)usage_end.ru_stime.tv_usec / 1e6;
        return user_time + sys_time;
    }

    void print_summary() const {
        printf("[%s] Time: %.6f s | CPU: %.6f s | Peak RAM: %.2f MB\n",
               phase_name.c_str(), elapsed_seconds(), get_cpu_time(), 
               get_peak_rss_mb());
    }
};

class ProfilerCSV {
public:
    struct Measurement {
        std::string phase;
        double time_seconds;
        double cpu_time_seconds;
        double peak_rss_mb;
        double current_rss_mb;
        int dataset_width;
        int dataset_height;
        int dataset_depth;
        int hausdorff_distance;
        std::string timestamp;
    };

    static void write_csv(const std::string& filename, 
                         const Measurement& m, 
                         bool write_header = false) {
        std::ofstream file;
        file.open(filename, std::ios_base::app);
        
        if (write_header) {
            file << "timestamp,phase,time_seconds,cpu_time_seconds,"
                 << "peak_rss_mb,current_rss_mb,dataset_width,"
                 << "dataset_height,dataset_depth,hausdorff_distance\n";
        }
        
        file << m.timestamp << ","
             << m.phase << ","
             << m.time_seconds << ","
             << m.cpu_time_seconds << ","
             << m.peak_rss_mb << ","
             << m.current_rss_mb << ","
             << m.dataset_width << ","
             << m.dataset_height << ","
             << m.dataset_depth << ","
             << m.hausdorff_distance << "\n";
        
        file.close();
    }

    static void append_measurement(const std::string& filename,
                                   const Measurement& measurement) {
        std::ifstream check(filename);
        const bool write_header = !check.good();
        check.close();
        write_csv(filename, measurement, write_header);
    }

    static std::string get_timestamp() {
        auto now = std::chrono::system_clock::now();
        auto time = std::chrono::system_clock::to_time_t(now);
        char buf[32];
        strftime(buf, sizeof(buf), "%Y-%m-%d %H:%M:%S", std::localtime(&time));
        return std::string(buf);
    }
};
