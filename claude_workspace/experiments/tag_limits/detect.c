// Thin wrapper around the AprilTag library that apriltag_ros uses (same version, same settings), for tag_limits.py.
#include <apriltag/apriltag.h>
#include <apriltag/tag36h11.h>
static apriltag_detector_t *td = 0;
void setup(double decimate, double sharpening, int threads) {
  if (!td) { td = apriltag_detector_create(); apriltag_detector_add_family_bits(td, tag36h11_create(), 2); }
  td->quad_decimate = decimate; td->quad_sigma = 0; td->refine_edges = 1; td->decode_sharpening = sharpening; td->nthreads = threads; }
int detect(unsigned char *buf, int w, int h, double *corners) {   // 1 = tag 0 found without a wrong bit (max_hamming: 0), 0 = nothing, -1 = wrong id
  image_u8_t im = {.width = w, .height = h, .stride = w, .buf = buf}; int r = 0;
  zarray_t *d = apriltag_detector_detect(td, &im);
  for (int i = 0; i < zarray_size(d); i++) { apriltag_detection_t *t; zarray_get(d, i, &t); if (t->hamming > 0) continue;
    if (t->id != 0) { if (!r) r = -1; continue; }
    r = 1; for (int k = 0; k < 4; k++) { corners[2*k] = t->p[k][0]; corners[2*k+1] = t->p[k][1]; } }
  apriltag_detections_destroy(d); return r; }
