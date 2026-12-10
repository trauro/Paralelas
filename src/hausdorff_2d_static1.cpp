#include <iostream>
#include <cmath>
#include <cstdlib>
#include <string>
#include <ctime>
#include <iomanip>
#include <sstream>
#include <fstream>
#include <cstring>
#include <omp.h>
#include "Profiler.h"
#include "BenchmarkDataset.h"

using namespace std;

#define DEFAULT_WIDTH 512
#define DEFAULT_HEIGHT 512

// Simple 2D Hausdorff implementation using morphological approach
inline void dilate_2d(const int id, bool *imgP, const int WIDTH, const int HEIGHT) {
	const int x = id % WIDTH, y = id / WIDTH;

	if (x + 1 < WIDTH) imgP[id + 1] = true;
	if (x - 1 >= 0) imgP[id - 1] = true;
	if (y + 1 < HEIGHT) imgP[id + WIDTH] = true;
	if (y - 1 >= 0) imgP[id - WIDTH] = true;
	// Diagonals
	if (x + 1 < WIDTH && y - 1 >= 0) imgP[id - WIDTH + 1] = true;
	if (x - 1 >= 0 && y - 1 >= 0) imgP[id - WIDTH - 1] = true;
	if (x + 1 < WIDTH && y + 1 < HEIGHT) imgP[id + WIDTH + 1] = true;
	if (x - 1 >= 0 && y + 1 < HEIGHT) imgP[id + WIDTH - 1] = true;
}

int hdCPUMorphology_2D(const bool *img1, const bool *img2, const int WIDTH, const int HEIGHT) {
	bool grownEnough = false;
	bool *img1P = new bool[WIDTH*HEIGHT], *img2P = new bool[WIDTH*HEIGHT],
		*img1PAux = new bool[WIDTH*HEIGHT], *img2PAux = new bool[WIDTH*HEIGHT];
	int currentId, dist = 0;
	
	// Populate arrays, saving original images
	#pragma omp parallel for schedule(static,1) collapse(2)
	for (int i = 0; i < HEIGHT; i++) {
		for (int j = 0; j < WIDTH; j++) {
			currentId = i*WIDTH + j;
			img1P[currentId] = img1[currentId];
			img2P[currentId] = img2[currentId];
			img1PAux[currentId] = img1[currentId];
			img2PAux[currentId] = img2[currentId];
		}
	}

	while (!grownEnough) {
		grownEnough = true;

		// Dilate images
		#pragma omp parallel for schedule(static,1) collapse(2)
		for (int i = 0; i < HEIGHT; i++) {
			for (int j = 0; j < WIDTH; j++) {
				currentId = i*WIDTH + j;
				if (img1PAux[currentId]) dilate_2d(currentId, img1P, WIDTH, HEIGHT);
				if (img2PAux[currentId]) dilate_2d(currentId, img2P, WIDTH, HEIGHT);
			}
		}
		
		// Update imagepAux
		#pragma omp parallel for schedule(static,1) collapse(2) reduction(&:grownEnough)
		for (int i = 0; i < HEIGHT; i++) {
			for (int j = 0; j < WIDTH; j++) {
				currentId = i*WIDTH + j;
				img1PAux[currentId] = img1P[currentId];
				img2PAux[currentId] = img2P[currentId];
				// Check if finished
				grownEnough &= (img2PAux[currentId] || !img1[currentId]) && (img1PAux[currentId] || !img2[currentId]);
			}
		}
		dist++;
	}

	delete[](img1P);
	delete[](img2P);
	delete[](img1PAux);
	delete[](img2PAux);

	return dist;
}

// Generate synthetic test data
void generate_test_image_2d(bool *img, int width, int height, int circle_x, int circle_y, int radius) {
	memset(img, 0, width * height * sizeof(bool));
	
	#pragma omp parallel for schedule(static,1) collapse(2)
	for (int i = 0; i < height; i++) {
		for (int j = 0; j < width; j++) {
			int dist_sq = (j - circle_x) * (j - circle_x) + (i - circle_y) * (i - circle_y);
			if (dist_sq < radius * radius) {
				img[i * width + j] = true;
			}
		}
	}
}

int main(int argc, char** argv) {
	Profiler prof_load, prof_prepare, prof_compute, prof_total;
	prof_total.begin("TOTAL 2D");
	const bool benchmark_mode = argc == 4 && string(argv[1]) == "--benchmark-2d";
	if (argc > 1 && !benchmark_mode) {
		cerr << "Usage: " << argv[0] << " [--benchmark-2d image_a.png image_b.png]\n";
		return 2;
	}
	int width = DEFAULT_WIDTH, height = DEFAULT_HEIGHT;
	bool *img1 = nullptr, *img2 = nullptr;
	cv::Mat source1, source2;

	printf("====================================\n");
	printf("ETAPA 3: HAUSDORFF 2D - OpenMP STATIC(1)\n");
	printf("Policy: schedule(static,1)\n");
	printf("====================================\n");
	printf("Threads disponibles: %d\n\n", omp_get_max_threads());

	// PHASE 1: Load/Generate data
	prof_load.begin("Image Loading");
	if (benchmark_mode) {
		try {
			source1 = benchmark_dataset::read_image_pair(argv[2], argv[3], source2);
		} catch (const std::exception& error) {
			cerr << "Dataset load error: " << error.what() << '\n';
			return 2;
		}
		width = source1.cols;
		height = source1.rows;
	} else {
		img1 = new bool[width * height];
		img2 = new bool[width * height];
		generate_test_image_2d(img1, width, height, width/2, height/2, 50);
		generate_test_image_2d(img2, width, height, width/2, height/2, 55);
	}
	
	prof_load.end();
	prof_load.print_summary();

	// PHASE 2: Prepare data
	prof_prepare.begin("Data Preparation");
	if (benchmark_mode) {
		img1 = new bool[width * height];
		img2 = new bool[width * height];
		benchmark_dataset::prepare_2d_mask(source1, img1);
		benchmark_dataset::prepare_2d_mask(source2, img2);
	}
	prof_prepare.end();
	prof_prepare.print_summary();
	printf("Dimensiones: %d x %d pixels\n", width, height);
	printf("Elementos totales: %d\n", width * height);

	// PHASE 3: Compute Hausdorff distance
	prof_compute.begin("Hausdorff Computation");
	int hausdorff_distance = hdCPUMorphology_2D(img1, img2, width, height);
	prof_compute.end();
	prof_compute.print_summary();

	prof_total.end();
	prof_total.print_summary();

	// Print timing summary
	printf("\n=== TIMING SUMMARY (2D) ===\n");
	printf("Load time:       %.6f seconds\n", prof_load.elapsed_seconds());
	printf("Prepare time:    %.6f seconds\n", prof_prepare.elapsed_seconds());
	printf("Compute time:    %.6f seconds\n", prof_compute.elapsed_seconds());
	printf("Total time:      %.6f seconds\n", prof_total.elapsed_seconds());
	printf("\n=== RESOURCE USAGE (2D) ===\n");
	printf("Peak RSS:        %.2f MB\n", prof_total.get_peak_rss_mb());
	printf("CPU time:        %.6f seconds\n", prof_total.get_cpu_time());
	printf("Hausdorff Dist:  %d\n", hausdorff_distance);
	printf("Dataset size:    %d x %d pixels (%d total elements)\n", 
	       width, height, width * height);
	printf("BENCHMARK_METRICS load_time=%.9f preparation_time=%.9f processing_time=%.9f execution_time=%.9f hausdorff_distance=%d process_cpu_time=%.9f peak_ram_mb=%.3f width=%d height=%d depth=1\n",
	       prof_load.elapsed_seconds(), prof_prepare.elapsed_seconds(),
	       prof_compute.elapsed_seconds(), prof_total.elapsed_seconds(),
	       hausdorff_distance, prof_total.get_cpu_time(),
	       prof_total.get_peak_rss_mb(), width, height);

	// Write to CSV
	if (!benchmark_mode) {
	string csv_file = "results/hausdorff_2d_static1.csv";
	ProfilerCSV::Measurement m;
	m.phase = "complete_run";
	m.time_seconds = prof_total.elapsed_seconds();
	m.cpu_time_seconds = prof_total.get_cpu_time();
	m.peak_rss_mb = prof_total.get_peak_rss_mb();
	m.current_rss_mb = prof_total.get_peak_rss_mb();
	m.dataset_width = width;
	m.dataset_height = height;
	m.dataset_depth = 1;
	m.hausdorff_distance = hausdorff_distance;
	ProfilerCSV::append_measurement(csv_file, m);
	printf("\n✓ Resultado guardado en: %s\n", csv_file.c_str());
	}

	delete[] img1;
	delete[] img2;

	printf("✓ Versión: OpenMP STATIC(1) schedule\n");
	printf("✓ Hilos utilizados: %d\n", omp_get_max_threads());

	return 0;
}
