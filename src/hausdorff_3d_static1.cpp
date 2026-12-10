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
#include "BoolVolume.h"

using namespace std;

#define WIDTH 128
#define HEIGHT 128
#define DEPTH 32

// Generate synthetic test volume (sphere)
void generate_test_volume_3d(Volume *vol, int x_center, int y_center, int z_center, int radius) {
	#pragma omp parallel for schedule(static,1) collapse(3)
	for (int d = 0; d < vol->getDepth(); d++) {
		for (int i = 0; i < vol->getHeight(); i++) {
			for (int j = 0; j < vol->getWidth(); j++) {
				int dx = j - x_center;
				int dy = i - y_center;
				int dz = d - z_center;
				int dist_sq = dx*dx + dy*dy + dz*dz;
				if (dist_sq < radius * radius) {
					vol->setVoxelValue(true, j, i, d);
				}
			}
		}
	}
}

// 3D Dilation for Hausdorff computation
inline void dilate_3d(const int x, const int y, const int z, Volume *v) {
	const int WIDTH = v->getWidth();
	const int HEIGHT = v->getHeight();
	const int DEPTH = v->getDepth();

	// 2D linear neighbors
	if (x + 1 < WIDTH) v->setVoxelValue(true, x + 1, y, z);
	if (x - 1 >= 0) v->setVoxelValue(true, x - 1, y, z);
	if (y + 1 < HEIGHT) v->setVoxelValue(true, x, y + 1, z);
	if (y - 1 >= 0) v->setVoxelValue(true, x, y - 1, z);

	// 2D diagonal neighbors
	if (x + 1 < WIDTH && y - 1 >= 0) v->setVoxelValue(true, x + 1, y - 1, z);
	if (x - 1 >= 0 && y - 1 >= 0) v->setVoxelValue(true, x - 1, y - 1, z);
	if (x + 1 < WIDTH && y + 1 < HEIGHT) v->setVoxelValue(true, x + 1, y + 1, z);
	if (x - 1 >= 0 && y + 1 < HEIGHT) v->setVoxelValue(true, x - 1, y + 1, z);

	// 3D linear neighbors
	if (z + 1 < DEPTH) v->setVoxelValue(true, x, y, z + 1);
	if (z - 1 >= 0) v->setVoxelValue(true, x, y, z - 1);

	// 3D front plane neighbors
	if (z + 1 < DEPTH) {
		if (x + 1 < WIDTH) v->setVoxelValue(true, x + 1, y, z + 1);
		if (x - 1 >= 0) v->setVoxelValue(true, x - 1, y, z + 1);
		if (y + 1 < HEIGHT) v->setVoxelValue(true, x, y + 1, z + 1);
		if (y - 1 >= 0) v->setVoxelValue(true, x, y - 1, z + 1);
		if (x + 1 < WIDTH && y - 1 >= 0) v->setVoxelValue(true, x + 1, y - 1, z + 1);
		if (x - 1 >= 0 && y - 1 >= 0) v->setVoxelValue(true, x - 1, y - 1, z + 1);
		if (x + 1 < WIDTH && y + 1 < HEIGHT) v->setVoxelValue(true, x + 1, y + 1, z + 1);
		if (x - 1 >= 0 && y + 1 < HEIGHT) v->setVoxelValue(true, x - 1, y + 1, z + 1);
	}

	// 3D back plane neighbors
	if (z - 1 >= 0) {
		if (x + 1 < WIDTH) v->setVoxelValue(true, x + 1, y, z - 1);
		if (x - 1 >= 0) v->setVoxelValue(true, x - 1, y, z - 1);
		if (y + 1 < HEIGHT) v->setVoxelValue(true, x, y + 1, z - 1);
		if (y - 1 >= 0) v->setVoxelValue(true, x, y - 1, z - 1);
		if (x + 1 < WIDTH && y - 1 >= 0) v->setVoxelValue(true, x + 1, y - 1, z - 1);
		if (x - 1 >= 0 && y - 1 >= 0) v->setVoxelValue(true, x - 1, y - 1, z - 1);
		if (x + 1 < WIDTH && y + 1 < HEIGHT) v->setVoxelValue(true, x + 1, y + 1, z - 1);
		if (x - 1 >= 0 && y + 1 < HEIGHT) v->setVoxelValue(true, x - 1, y + 1, z - 1);
	}
}

int hdCPUMorphology_3D(Volume *v1, Volume *v2) {
	bool grownEnough = false;

	const int WIDTH = v1->getWidth();
	const int HEIGHT = v1->getHeight();
	const int DEPTH = v1->getDepth();

	Volume *v1p = new Volume(WIDTH, HEIGHT, DEPTH);
	Volume *v1Aux = new Volume(WIDTH, HEIGHT, DEPTH);
	Volume *v2p = new Volume(WIDTH, HEIGHT, DEPTH);
	Volume *v2Aux = new Volume(WIDTH, HEIGHT, DEPTH);

	int dist = 0;

	// Populate auxiliary arrays (initialization)
	#pragma omp parallel for schedule(static,1) collapse(3)
	for (int d = 0; d < DEPTH; d++) {
		for (int i = 0; i < HEIGHT; i++) {
			for (int j = 0; j < WIDTH; j++) {
				const int v1V = v1->getVoxelValue(j, i, d);
				const int v2V = v2->getVoxelValue(j, i, d);

				v1p->setVoxelValue(v1V, j, i, d);
				v2p->setVoxelValue(v2V, j, i, d);
				v1Aux->setVoxelValue(v1V, j, i, d);
				v2Aux->setVoxelValue(v2V, j, i, d);
			}
		}
	}

	// Actual processing
	while (!grownEnough) {
		grownEnough = true;

		// Dilate images
		#pragma omp parallel for schedule(static,1) collapse(3)
		for (int d = 0; d < DEPTH; d++) {
			for (int i = 0; i < HEIGHT; i++) {
				for (int j = 0; j < WIDTH; j++) {
					if (v1Aux->getVoxelValue(j, i, d)) dilate_3d(j, i, d, v1p);
					if (v2Aux->getVoxelValue(j, i, d)) dilate_3d(j, i, d, v2p);
				}
			}
		}

		// Update imagepAux
		#pragma omp parallel for schedule(static,1) collapse(3) reduction(&:grownEnough)
		for (int d = 0; d < DEPTH; d++) {
			for (int i = 0; i < HEIGHT; i++) {
				for (int j = 0; j < WIDTH; j++) {
					const int v1V = v1p->getVoxelValue(j, i, d);
					const int v2V = v2p->getVoxelValue(j, i, d);
					v1Aux->setVoxelValue(v1V, j, i, d);
					v2Aux->setVoxelValue(v2V, j, i, d);

					// Check if finished
					grownEnough &= (v2V || !v1->getVoxelValue(j, i, d))
						&& (v1V || !v2->getVoxelValue(j, i, d));
				}
			}
		}
		dist++;
	}

	delete v1p;
	delete v2p;
	delete v1Aux;
	delete v2Aux;

	return dist;
}

int main(int argc, char** argv) {
	Profiler prof_load, prof_prepare, prof_compute, prof_total;
	prof_total.begin("TOTAL 3D");

	printf("====================================\n");
	printf("ETAPA 3: HAUSDORFF 3D - OpenMP STATIC(1)\n");
	printf("Policy: schedule(static,1)\n");
	printf("====================================\n");
	printf("Dimensiones: %d x %d x %d voxels\n", WIDTH, HEIGHT, DEPTH);
	printf("Elementos totales: %d\n", WIDTH * HEIGHT * DEPTH);
	printf("Threads disponibles: %d\n\n", omp_get_max_threads());

	// PHASE 1: Load/Generate data
	prof_load.begin("Volume Loading");
	Volume *v1 = new Volume(WIDTH, HEIGHT, DEPTH);
	Volume *v2 = new Volume(WIDTH, HEIGHT, DEPTH);

	generate_test_volume_3d(v1, WIDTH/2, HEIGHT/2, DEPTH/2, 20);
	generate_test_volume_3d(v2, WIDTH/2, HEIGHT/2, DEPTH/2, 22);

	prof_load.end();
	prof_load.print_summary();

	// PHASE 2: Prepare data
	prof_prepare.begin("Data Preparation");
	// Volumes already loaded and prepared
	prof_prepare.end();
	prof_prepare.print_summary();

	// PHASE 3: Compute Hausdorff distance
	prof_compute.begin("Hausdorff Computation");
	int hausdorff_distance = hdCPUMorphology_3D(v1, v2);
	prof_compute.end();
	prof_compute.print_summary();

	prof_total.end();
	prof_total.print_summary();

	// Print timing summary
	printf("\n=== TIMING SUMMARY (3D) ===\n");
	printf("Load time:       %.6f seconds\n", prof_load.elapsed_seconds());
	printf("Prepare time:    %.6f seconds\n", prof_prepare.elapsed_seconds());
	printf("Compute time:    %.6f seconds\n", prof_compute.elapsed_seconds());
	printf("Total time:      %.6f seconds\n", prof_total.elapsed_seconds());
	printf("\n=== RESOURCE USAGE (3D) ===\n");
	printf("Peak RSS:        %.2f MB\n", prof_total.get_peak_rss_mb());
	printf("CPU time:        %.6f seconds\n", prof_total.get_cpu_time());
	printf("Hausdorff Dist:  %d\n", hausdorff_distance);
	printf("Dataset size:    %d x %d x %d voxels (%d total elements)\n", 
	       WIDTH, HEIGHT, DEPTH, WIDTH * HEIGHT * DEPTH);

	// Write to CSV
	string csv_file = "results/hausdorff_3d_static1.csv";
	ProfilerCSV::Measurement m;
	m.phase = "complete_run";
	m.time_seconds = prof_total.elapsed_seconds();
	m.cpu_time_seconds = prof_total.get_cpu_time();
	m.peak_rss_mb = prof_total.get_peak_rss_mb();
	m.current_rss_mb = prof_total.get_current_rss_mb();
	m.dataset_width = WIDTH;
	m.dataset_height = HEIGHT;
	m.dataset_depth = DEPTH;
	m.hausdorff_distance = hausdorff_distance;
	
	ProfilerCSV::write_csv(csv_file, m, true);
	printf("\n✓ Resultado guardado en: %s\n", csv_file.c_str());
	printf("✓ Versión: OpenMP STATIC(1) schedule\n");
	printf("✓ Hilos utilizados: %d\n", omp_get_max_threads());

	delete v1;
	delete v2;

	printf("\n====================================\n");

	return 0;
}
