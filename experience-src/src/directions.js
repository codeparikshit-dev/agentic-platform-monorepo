// Connect destinations through visible intersections, including bridge entrances.
export function route(start,end,blocked){
 const nodes=[start,end]
 for(const x of [-84,-55,-24,0,24,55,68,84])
 for(const z of [-44,-36,-12,0,24,36,62]) nodes.push([x,z])
 const cost=nodes.map(()=>Infinity),prev=[],done=new Set()
 cost[0]=0
 while(true){
 let i=-1
 cost.forEach((v,j)=>{if(!done.has(j)&&v<(cost[i]??Infinity))i=j})
 if(i<0)return []
 if(i===1)break
 done.add(i)
 const [x,z]=nodes[i]
 nodes.forEach(([a,b],j)=>{
 const d=Math.hypot(a-x,b-z)
 if(done.has(j)||cost[i]+d>=cost[j])return
 for(let t=0;t<=Math.ceil(d*3);t++){
 const f=t/Math.max(1,Math.ceil(d*3))
 if(blocked(x+(a-x)*f,z+(b-z)*f))return
 }
 cost[j]=cost[i]+d
 prev[j]=i
 })
 }
 const path=[]
 for(let i=1;i;i=prev[i])path.unshift(nodes[i])
 return path
}
