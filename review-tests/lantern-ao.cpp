// Offline diffuse visibility for Lantern Reach. GNU/Linux (little-endian).
// g++ -std=c++17 -O3 -fopenmp review-tests/lantern-ao.cpp -o bake
// ./bake mesh.f32 visibility.bin radius_in_metres
// Input is an unindexed triangle list, float32 x,y,z,nx,ny,nz per corner,
// Y up. Output is one byte per input corner in the same order, 255 for open
// sky. Multiply indirect light only. Direct illumination remains dynamic.
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>

struct V {
    float x, y, z;
    float operator[](int i) const { return i == 0 ? x : i == 1 ? y : z; }
    V operator+(V b) const { return {x+b.x,y+b.y,z+b.z}; }
    V operator-(V b) const { return {x-b.x,y-b.y,z-b.z}; }
    V operator*(float s) const { return {x*s,y*s,z*s}; }
    float dot(V b) const { return x*b.x+y*b.y+z*b.z; }
    V cross(V b) const { return {y*b.z-z*b.y,z*b.x-x*b.z,x*b.y-y*b.x}; }
    float length() const { return std::sqrt(dot(*this)); }
    V unit() const { return *this * (1.f/std::max(length(),1e-20f)); }
};

struct Bounds {
    V lo{1e30f,1e30f,1e30f}, hi{-1e30f,-1e30f,-1e30f};
    void grow(V p) {
        lo = {std::min(lo.x,p.x),std::min(lo.y,p.y),std::min(lo.z,p.z)};
        hi = {std::max(hi.x,p.x),std::max(hi.y,p.y),std::max(hi.z,p.z)};
    }
    float area() const {
        V d=hi-lo;
        return d.x*d.y+d.z*(d.x+d.y);
    }
    // Segment vs. three slabs. Avoid NaNs at axis-aligned boundaries.
    bool hit(V p,V inv,float t) const {
        float a=(lo.x-p.x)*inv.x,b=(hi.x-p.x)*inv.x;
        float c=(lo.y-p.y)*inv.y,d=(hi.y-p.y)*inv.y;
        float e=(lo.z-p.z)*inv.z,f=(hi.z-p.z)*inv.z;
        return std::max(std::max(0.f,std::min(a,b)),std::max(std::min(c,d),std::min(e,f))) <=
               std::min(std::min(t,std::max(a,b)),std::min(std::max(c,d),std::max(e,f)));
    }
};

struct Vertex { V p,n; };
struct Triangle { V p,u,v,centre; };
struct Node { Bounds box; int begin,end,left=-1,right=-1,axis=0; };

struct Tree {
    std::vector<Triangle> tri;
    std::vector<Node> nodes;

    // Surface-area heuristic using a small set of candidate partitions.
    int build(int begin,int end) {
        Node node{{},begin,end};
        Bounds centres;
        for (int i=begin;i<end;i++) {
            const Triangle& t=tri[i];
            node.box.grow(t.p); node.box.grow(t.p+t.u); node.box.grow(t.p+t.v);
            centres.grow(t.centre);
        }
        int id=nodes.size();
        nodes.push_back(node);
        if (end-begin<=5) return id;
        float cost=node.box.area()*(end-begin);
        float split=0;
        int axis=-1;
        for (int k=0;k<3;k++) {
            const float low=centres.lo[k], span=centres.hi[k]-low;
            if (span<=1e-7f) continue;
            for (int s=1;s<8;s++) {
                float mid=low+span*(s/8.f);
                Bounds b[2];
                int count[2]={};
                for (int i=begin;i<end;i++) {
                    const Triangle& t=tri[i];
                    int side=t.centre[k]>=mid;
                    b[side].grow(t.p); b[side].grow(t.p+t.u); b[side].grow(t.p+t.v);
                    count[side]++;
                }
                if (!count[0] || !count[1]) continue;
                float score=count[0]*b[0].area()+count[1]*b[1].area();
                if (score<cost) { cost=score; split=mid; axis=k; }
            }
        }
        if (axis>=0) {
            int mid=std::partition(tri.begin()+begin,tri.begin()+end,
                [=](const Triangle& t){return t.centre[axis]<split;})-tri.begin();
            nodes[id].axis=axis;
            nodes[id].left=build(begin,mid);
            nodes[id].right=build(mid,end);
        }
        return id;
    }

    // Two-sided ray/triangle tests. Front and back faces can both cast shadows.
    float trace(int id,V p,V d,V inv,float eps,float limit) const {
        const Node& n=nodes[id];
        if (!n.box.hit(p,inv,limit)) return limit;
        if (n.left>=0) {
            bool f=d[n.axis]>=0;
            limit=trace(f?n.left:n.right,p,d,inv,eps,limit);
            return trace(f?n.right:n.left,p,d,inv,eps,limit);
        }
        for (int i=n.begin;i<n.end;i++) {
            const Triangle& t=tri[i];
            V h=d.cross(t.v);
            float det=t.u.dot(h);
            if (std::abs(det)<1e-14f) continue;
            V s=p-t.p;
            float u=s.dot(h)/det;
            if (u<0 || u>1) continue;
            V q=s.cross(t.u);
            float v=d.dot(q)/det;
            if (v<0 || u+v>1) continue;
            float dist=t.v.dot(q)/det;
            if (dist>eps && dist<limit) limit=dist;
        }
        return limit;
    }
    float distance(V p,V d,float eps,float limit) const {
        auto inv=[](float v){ return 1.f/(std::abs(v)<1e-16f ? 1e-16f : v); };
        return trace(0,p,d,{inv(d.x),inv(d.y),inv(d.z)},eps,limit);
    }
};

// Inset toward the incident face to avoid tracing along a joint or from
// inside an adjoining board. Clamp each component for thin ropes and rails.
V inset(V edge,float r) { return edge*std::min(.15f,.004f*r/std::max(edge.length(),1e-9f)); }
struct Sample { V p,n; V shift{}; int count=0; bool joint=false; };

constexpr int rays=96;
std::array<V,rays> directions() {
    std::array<V,rays> disk;
    for (int i=0;i<rays;i++) {
        float r2=(i+.5f)/rays, a=2.39996323f*i;
        disk[i]={std::sqrt(r2)*std::cos(a),std::sqrt(r2)*std::sin(a),std::sqrt(1-r2)};
    }
    return disk;
}

uint8_t visibility(const Tree& scene,const Sample& s,float radius) {
    static const auto disk=directions(); // Low-discrepancy cosine hemisphere.
    // Stay on the tangent plane. Averaging shifts into a rounded surface
    // would place ray origins inside small objects such as rope strands.
    V n=s.n, p=s.p+(s.shift-n*n.dot(s.shift))*(1.f/s.count);
    V u=n.cross(std::abs(n.y)<.9f ? V{0,1,0} : V{1,0,0}).unit(),v=n.cross(u);
    float eps=std::max(1e-5f,std::min(radius*.0001f,.00025f));
    // Correct inverted faces on closed solids. Leave an open sheet such as a
    // sail alone if both sides have sky access. Only flip when enclosed.
    auto open=[&](float side){
        int count=0;
        for (int i=3;i<rays;i+=8) {
            V a=disk[i],d=u*a.x+v*a.y+n*(side*a.z);
            count+=scene.distance(p+n*(side*eps),d,eps,1e6f)==1e6f;
        }
        return count;
    };
    if (s.joint && open(1)==0 && open(-1)>=3) n=n*(-1);
    p=p+n*eps;
    float visible=0,total=0;
    for (V a:disk) {
        V d=u*a.x+v*a.y+n*a.z;
        float w=.33f+.67f*std::max(d.y,0.f);
        float t=scene.distance(p,d,eps,radius)/radius;
        // Fade blockers smoothly to zero influence at the search radius.
        visible+=w*t*(2-t);
        total+=w;
    }
    return uint8_t(std::round(255*visible/total));
}

int main(int argc,char** argv) try {
    if (argc!=4) throw std::runtime_error("usage: bake mesh.f32 visibility.bin radius_in_metres");
    size_t pos;
    float radius=std::stof(argv[3],&pos);
    if (!std::isfinite(radius) || radius<=0 || argv[3][pos]) throw std::runtime_error("invalid radius");
    static_assert(sizeof(Vertex)==24);
    std::ifstream file(argv[1],std::ios::binary|std::ios::ate);
    auto size=file.tellg();
    if (size<=0 || size%(3*sizeof(Vertex))) throw std::runtime_error("missing or incomplete triangles");
    std::vector<Vertex> mesh(size/sizeof(Vertex));
    if (!file.seekg(0).read((char*)mesh.data(),size)) throw std::runtime_error("read failed");
    for (const auto& a:mesh)
        if (!std::isfinite(a.p.length()) || !std::isfinite(a.n.length()))
            throw std::runtime_error("non-finite input");

    Tree scene;
    std::vector<int> ids;
    std::map<std::array<float,6>,int> byCorner;
    std::vector<Sample> samples;
    for (size_t i=0;i<mesh.size();i+=3) {
        V p=mesh[i].p,u=mesh[i+1].p-p,v=mesh[i+2].p-p;
        V normal=u.cross(v);
        if (normal.length()>1e-12f) scene.tri.push_back({p,u,v,p+(u+v)*(1.f/3)});
        for (int k=0;k<3;k++) {
            Vertex a=mesh[i+k];
            V n=(a.n.length()>1e-8f ? a.n : normal).unit();
            if (n.length()<.5f) n={0,1,0};
            auto [it,inserted]=byCorner.emplace(std::array<float,6>{a.p.x,a.p.y,a.p.z,n.x,n.y,n.z},samples.size());
            if (inserted) samples.push_back({a.p,n});
            auto& s=samples[it->second];
            s.shift=s.shift+inset(mesh[i+(k+1)%3].p-a.p,radius)+inset(mesh[i+(k+2)%3].p-a.p,radius);
            ++s.count;
            ids.push_back(it->second);
        }
    }
    // A blocker directly overhead can also hide the whole sky. Reserve
    // normal correction for corners shared by non-coplanar surfaces.
    for (auto start=byCorner.begin(); start!=byCorner.end();) {
        auto end=start;
        const Sample& a=samples[start->second];
        bool joint=false;
        while (end!=byCorner.end()) {
            const Sample& b=samples[end->second];
            if (b.p.x!=a.p.x || b.p.y!=a.p.y || b.p.z!=a.p.z) break;
            if (std::abs(a.n.dot(b.n))<.999f) joint=true;
            ++end;
        }
        while (start!=end) samples[(start++)->second].joint=joint;
    }
    if (scene.tri.empty()) throw std::runtime_error("no faces with non-zero area");
    scene.build(0,scene.tri.size());
    std::vector<uint8_t> values(samples.size());
    #pragma omp parallel for schedule(dynamic,64)
    for (size_t i=0;i<samples.size();i++) values[i]=visibility(scene,samples[i],radius);
    std::ofstream out(argv[2],std::ios::binary);
    for (int id:ids) out.put(char(values[id]));
    out.close();
    if (!out) throw std::runtime_error("write failed");
    std::cerr<<samples.size()<<" samples, "<<ids.size()<<" corners baked\n";
    return 0;
} catch (const std::exception& e) {
    std::cerr<<e.what()<<'\n';
    return 1;
}
