// Rasterise a closed triangle mesh onto an XYZ grid in millimetres.
// Distances beyond a narrow band are clipped. Negative values are inside.
// Source faces are expected to form a closed surface, with no doubled sheets.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

struct Vec {
    double x, y, z;
    Vec operator+(Vec b) const { return {x+b.x, y+b.y, z+b.z}; }
    Vec operator-(Vec b) const { return {x-b.x, y-b.y, z-b.z}; }
    Vec operator*(double f) const { return {x*f, y*f, z*f}; }
    double dot(Vec b) const { return x*b.x+y*b.y+z*b.z; }
    double mag2() const { return dot(*this); }
};

static inline double segment2(Vec d, Vec e) {
    double t = std::clamp(d.dot(e)/e.mag2(), 0., 1.);
    return (d - e*t).mag2();
}

extern "C" void raster(const double *tri, int nt, const double *origin, double step,
                       int nx, int ny, int nz, double band, float *out) {
    const Vec start{origin[0], origin[1], origin[2]};
    const double lim = band/step;
    std::vector<uint8_t> parity(nx*ny*nz,0);
    std::fill_n(out, nx*ny*nz, float(lim*lim));
    for (int index=0; index<nt; ++index, tri+=9) {
        auto get = [&](int i) { return (Vec{tri[i],tri[i+1],tri[i+2]}-start)*(1./step); };
        Vec a=get(0), b=get(3), c=get(6), u=b-a, v=c-a;
        double uu=u.mag2(), uv=u.dot(v), vv=v.mag2(), det=uu*vv-uv*uv;
        if(det<=1e-18) continue;
        double lo_x=std::min({a.x,b.x,c.x}), hi_x=std::max({a.x,b.x,c.x});
        double lo_y=std::min({a.y,b.y,c.y}), hi_y=std::max({a.y,b.y,c.y});
        double lo_z=std::min({a.z,b.z,c.z}), hi_z=std::max({a.z,b.z,c.z});
        // Parity walk along X. Use a fractional origin so rays avoid mesh edges.
        double d=u.y*v.z-u.z*v.y;
        if(std::abs(d)>1.e-15) {
            for(int y=std::max(0,int(std::ceil(lo_y))); y<=hi_y && y<ny; ++y)
            for(int z=std::max(0,int(std::ceil(lo_z))); z<=hi_z && z<nz; ++z) {
                double s=((y-a.y)*v.z-(z-a.z)*v.y)/d;
                double t=((z-a.z)*u.y-(y-a.y)*u.z)/d;
                if(s<0 || t<0 || s+t>1) continue;
                int x=std::max(0,int(std::ceil(a.x+s*u.x+t*v.x)));
                if(x<nx) parity[(x*ny+y)*nz+z]^=1;
            }
        }
        for(int x=std::max(0,int(std::ceil(lo_x-lim))); x<=hi_x+lim && x<nx; ++x)
        for(int y=std::max(0,int(std::ceil(lo_y-lim))); y<=hi_y+lim && y<ny; ++y)
        for(int z=std::max(0,int(std::ceil(lo_z-lim))); z<=hi_z+lim && z<nz; ++z) {
            Vec q{double(x),double(y),double(z)}, h=q-a;
            double hu=h.dot(u), hv=h.dot(v);
            double s=(hu*vv-hv*uv)/det, t=(hv*uu-hu*uv)/det;
            double r;
            if (s>=0 && t>=0 && s+t<=1) {
                r=(h-u*s-v*t).mag2();
            } else {
                r=std::min({segment2(h,u),segment2(h,v),segment2(q-b,c-b)});
            }
            float &best=out[(x*ny+y)*nz+z];
            best=std::min(best,float(r));
        }
    }
    for(int p=0; p<ny*nz; ++p) {
        bool inside=false;
        for(int x=0; x<nx; ++x) {
            int addr=x*ny*nz+p;
            inside^=parity[addr];
            out[addr]=std::sqrt(out[addr])*(inside?-step:step);
        }
    }
}
